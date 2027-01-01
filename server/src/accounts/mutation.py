import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth import login, logout, update_session_auth_hash
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from activity.mutation import ActivityMutationService

from .models import LoginAttempt, LoginOutcome, PasswordReset, Role, RolePermission, User, UserStatus
from .utils import (
    EmailTaken,
    BAD_CODE_SENTENCE,
    DISABLED_SENTENCE,
    PENDING_SENTENCE,
    REJECTED_SENTENCE,
    REQUEST_RECEIVED_SENTENCE,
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
            elif user.status in (UserStatus.PENDING, UserStatus.REJECTED):
                # Told only to someone who knows the password, so the screen never says who has asked.
                if user.check_password(password):
                    pending = user.status == UserStatus.PENDING
                    outcome = LoginOutcome.PENDING if pending else LoginOutcome.REJECTED
                    message = PENDING_SENTENCE if pending else REJECTED_SENTENCE
                else:
                    outcome, message = LoginOutcome.WRONG_PASSWORD, WRONG_SENTENCE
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


MAX_WAITING = 100  # a public page must not let anyone fill the list forever
RESET_MINUTES = 30
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I to mix up


def _hash(code: str) -> str:
    clean = "".join(c for c in code.upper() if c.isalnum())
    return hashlib.sha256(clean.encode()).hexdigest()


class AccessMutationService:
    """A person asks for access and chooses their own password. An admin only approves (and picks a role)
    or rejects. No admin ever types, sees or sets a password."""

    @staticmethod
    def request(data: dict) -> None:
        email = normalise_email(data["email"])
        if data["password"].lower() == email:
            raise ValidationError({"detail": "The password cannot be the email address."})
        with transaction.atomic():
            user = User.objects.select_for_update().filter(email=email).first()
            if user is None:
                if User.objects.filter(status=UserStatus.PENDING).count() >= MAX_WAITING:
                    raise ValidationError({"detail": "Too many registrations are waiting. Try again later."})
                user = User.objects.create_user(
                    email, data["password"], name=data["name"].strip(), organisation=data["organisation"].strip(),
                    requested_role=data["requested_role"], status=UserStatus.PENDING,
                )
            elif user.status == UserStatus.REJECTED:  # may ask again
                user.name, user.organisation, user.status = data["name"].strip(), data["organisation"].strip(), UserStatus.PENDING
                user.requested_role = data["requested_role"]
                user.set_password(data["password"])
                user.save(update_fields=["name", "organisation", "requested_role", "status", "password"])
            else:
                return  # already asked, or already has an account: nothing changes, and the answer is the same
            ActivityMutationService.record(None, "user.requested", "user", user.id, "Received a registration for an account")

    @staticmethod
    def _waiting(user_id) -> User:
        user = User.objects.select_for_update(of=("self",)).select_related("role").filter(id=user_id).first()  # lock only this row: PostgreSQL refuses to lock the empty role beside it
        if user is None:
            raise NotFound("User not found.")
        if user.status != UserStatus.PENDING:
            raise ValidationError({"detail": "This account is not waiting for approval."})
        return user

    @staticmethod
    def approve(actor_id, user_id, role_id) -> User:
        role = Role.objects.filter(id=role_id).first()
        if role is None:
            raise ValidationError({"detail": "That role does not exist."})
        with transaction.atomic():
            user = AccessMutationService._waiting(user_id)
            if str(user.id) == str(actor_id):
                raise ValidationError({"detail": "You cannot approve your own request."})
            user.status, user.role = UserStatus.ACTIVE, role
            user.save(update_fields=["status", "role"])
            ActivityMutationService.record(
                actor_id, "user.approved", "user", user.id, f"Approved a registration with the role {role.name}"
            )
        return user

    @staticmethod
    def reject(actor_id, user_id) -> User:
        with transaction.atomic():
            user = AccessMutationService._waiting(user_id)
            user.status = UserStatus.REJECTED
            user.save(update_fields=["status"])
            ActivityMutationService.record(actor_id, "user.rejected", "user", user.id, "Rejected a registration")
        return user

    @staticmethod
    def allow_reset(actor_id, user_id) -> str:
        """Makes a one-time code. It is shown once, to the admin, to pass to the person. It cannot be read again."""
        with transaction.atomic():
            user = User.objects.select_for_update().filter(id=user_id).first()
            if user is None:
                raise NotFound("User not found.")
            if user.status != UserStatus.ACTIVE:
                raise ValidationError({"detail": "Only an active account can have its password reset."})
            if str(user.id) == str(actor_id):
                raise ValidationError({"detail": "Change your own password from your own account."})
            PasswordReset.objects.filter(user=user, used_at__isnull=True).delete()  # an older code stops working
            raw = "".join(secrets.choice(CODE_LETTERS) for _ in range(12))
            PasswordReset.objects.create(
                user=user, code_hash=_hash(raw), created_by_id=actor_id,
                expires_at=timezone.now() + timedelta(minutes=RESET_MINUTES),
            )
            ActivityMutationService.record(
                actor_id, "user.reset_allowed", "user", user.id, f"Allowed a password reset, valid for {RESET_MINUTES} minutes"
            )
        return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"

    @staticmethod
    def reset_password(email: str, code: str, new_password: str) -> None:
        now = timezone.now()
        with transaction.atomic():
            user = User.objects.select_for_update().filter(email=normalise_email(email)).first()
            reset = (
                PasswordReset.objects.select_for_update()
                .filter(user=user, code_hash=_hash(code), used_at__isnull=True, expires_at__gt=now).first()
                if user is not None and user.status == UserStatus.ACTIVE else None
            )
            if reset is None:
                raise ValidationError({"detail": BAD_CODE_SENTENCE})
            if new_password.lower() == user.email:
                raise ValidationError({"detail": "The password cannot be the email address."})
            reset.used_at = now
            reset.save(update_fields=["used_at"])
            user.set_password(new_password)
            user.failed_login_count, user.locked_until = 0, None
            user.save(update_fields=["password", "failed_login_count", "locked_until"])
            _end_all_sessions(user.id)  # every device must sign in again with the new password
            ActivityMutationService.record(
                user.id, "user.password_reset", "user", user.id, "Chose a new password with a one-time code"
            )


def _end_all_sessions(user_id) -> None:
    from django.contrib.sessions.models import Session

    for session in Session.objects.filter(expire_date__gt=timezone.now()):
        if session.get_decoded().get("_auth_user_id") == str(user_id):
            session.delete()


class UserMutationService:
    @staticmethod
    def update(actor_id, user_id, data: dict) -> User:
        with transaction.atomic():
            user = User.objects.select_for_update(of=("self",)).select_related("role").filter(id=user_id).first()
            if user is None:
                raise NotFound("User not found.")
            if user.status in (UserStatus.PENDING, UserStatus.REJECTED):
                raise ValidationError({"detail": "Approve or reject this request first."})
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
