from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth import login, logout, update_session_auth_hash
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from activity.mutation import ActivityMutationService

from .models import LoginAttempt, LoginOutcome, Role, RolePermission, User, UserStatus
from .utils import (
    EmailTaken,
    DISABLED_SENTENCE,
    LOCK_AFTER_FAILURES,
    LOCK_MINUTES,
    LOCKED_NOW_SENTENCE,
    WRONG_SENTENCE,
    locked_sentence,
    normalise_email,
)


@dataclass(frozen=True)
class SignInResult:
    user: User | None
    outcome: str
    message: str  # a plain sentence for the person; empty when it worked


class AuthMutationService:
    @staticmethod
    def sign_in(
        request: HttpRequest,
        email: str,
        password: str,
        ip_address: str | None,
        now: datetime | None = None,
    ) -> SignInResult:
        now = now or timezone.now()  # the day/time is an argument, so a test can pass any time
        email = normalise_email(email)
        user_to_login: User | None = None

        # One action, one transaction: the counter and the attempt row are saved together.
        with transaction.atomic():
            user = User.objects.select_for_update().filter(email=email).first()
            if user is None:
                outcome, message = LoginOutcome.UNKNOWN_EMAIL, WRONG_SENTENCE
            elif not user.is_active:
                outcome, message = LoginOutcome.DISABLED, DISABLED_SENTENCE
            elif user.locked_until and user.locked_until > now:
                outcome = LoginOutcome.LOCKED
                message = locked_sentence(user.locked_until, now)
            elif not user.check_password(password):
                outcome, message = LoginOutcome.WRONG_PASSWORD, WRONG_SENTENCE
                user.failed_login_count += 1
                if user.failed_login_count >= LOCK_AFTER_FAILURES:
                    user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                    user.failed_login_count = 0
                    message = LOCKED_NOW_SENTENCE
                user.save(update_fields=["failed_login_count", "locked_until"])
            else:
                outcome, message = LoginOutcome.SUCCESS, ""
                user.failed_login_count = 0
                user.locked_until = None
                user.save(update_fields=["failed_login_count", "locked_until"])
                user_to_login = user

            LoginAttempt.objects.create(
                email=email[:254], ip_address=ip_address, outcome=outcome
            )

        if user_to_login is not None:
            login(request, user_to_login)  # starts this device's session
        return SignInResult(user_to_login, outcome, message)

    @staticmethod
    def sign_out(request: HttpRequest) -> None:
        # Ends only this device's session. Other devices stay signed in.
        logout(request)


    @staticmethod
    def change_password(request: HttpRequest, current: str, new: str) -> None:
        """Only this device stays signed in: every other device must sign in again."""
        user = request.user
        if not user.check_password(current):
            raise ValidationError({"detail": "The current password is wrong."})
        if new == current or new.lower() == user.email:
            raise ValidationError({"detail": "Choose a new password that is different."})
        with transaction.atomic():
            user.set_password(new)
            user.save(update_fields=["password"])
            ActivityMutationService.record(
                user.id, "user.password_changed", "user", user.id, "Changed their own password"
            )
        update_session_auth_hash(request, user)  # keeps this device signed in


class UserMutationService:
    @staticmethod
    def create(actor_id, data: dict) -> User:
        role = Role.objects.filter(id=data["role_id"]).first()
        if role is None:
            raise ValidationError({"detail": "That role does not exist."})
        email = normalise_email(data["email"])
        if data["password"].lower() == email:
            raise ValidationError({"detail": "The password cannot be the email address."})
        try:
            with transaction.atomic():
                user = User.objects.create_user(email, data["password"], name=data["name"].strip(), role=role)
                ActivityMutationService.record(
                    actor_id, "user.created", "user", user.id, f"Created an account with the role {role.name}"
                )
        except IntegrityError:
            raise EmailTaken()
        return user

    @staticmethod
    def update(actor_id, user_id, data: dict) -> User:
        with transaction.atomic():
            user = User.objects.select_for_update(of=("self",)).select_related("role").filter(id=user_id).first()
            if user is None:
                raise NotFound("User not found.")
            changes = []
            if "role_id" in data and str(data["role_id"]) != str(user.role_id):
                role = Role.objects.filter(id=data["role_id"]).first()
                if role is None:
                    raise ValidationError({"detail": "That role does not exist."})
                changes.append(f"role to {role.name}")
                user.role = role
            if "status" in data and data["status"] != user.status:
                changes.append("disabled the account" if data["status"] == UserStatus.DISABLED else "enabled the account")
                user.status = data["status"]
            if "name" in data and data["name"].strip() != user.name:
                user.name = data["name"].strip()
                changes.append("name")
            if not changes:
                return user
            own_change = str(user.id) == str(actor_id) and any(
                c.startswith("role") or c.endswith("the account") for c in changes
            )
            if own_change:
                raise ValidationError({"detail": "You cannot change your own role or disable your own account."})
            UserMutationService._keep_one_admin(user)
            user.save()
            ActivityMutationService.record(
                actor_id, "user.updated", "user", user.id, f"Changed {', '.join(changes)} for an account"
            )
        return user

    @staticmethod
    def _keep_one_admin(user: User) -> None:
        """The system must never be left with nobody who can manage users."""
        others = (
            User.objects.filter(status=UserStatus.ACTIVE, role__permissions__permission="users.manage")
            .exclude(id=user.id)
            .exists()
        )
        still_admin = (
            user.status == UserStatus.ACTIVE
            and RolePermission.objects.filter(role=user.role, permission="users.manage").exists()
        )
        if not others and not still_admin:
            raise ValidationError({"detail": "At least one active account must be able to manage users."})
