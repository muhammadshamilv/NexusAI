from datetime import datetime
from math import ceil

from .models import User

LOCK_AFTER_FAILURES = 5
LOCK_MINUTES = 15

WRONG_SENTENCE = "The email or password is wrong."
DISABLED_SENTENCE = "This account is disabled. Ask an administrator."
LOCKED_NOW_SENTENCE = "Too many wrong passwords. This account is locked for 15 minutes."


def normalise_email(email: str) -> str:
    return email.strip().lower()


def locked_sentence(locked_until: datetime, now: datetime) -> str:
    minutes = max(1, ceil((locked_until - now).total_seconds() / 60))
    unit = "minute" if minutes == 1 else "minutes"
    return f"This account is locked after too many wrong passwords. Try again in {minutes} {unit}."


def to_current_user(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role.name if user.role else None,
    }
