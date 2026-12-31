from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth import login, logout
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from .models import LoginAttempt, LoginOutcome, User
from .utils import (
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
