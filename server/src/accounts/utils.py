import functools
import json
from datetime import datetime
from math import ceil

from django.conf import settings
from rest_framework.exceptions import PermissionDenied

from .models import User
from .query import AccountQueryService

LOCK_AFTER_FAILURES = 5
LOCK_MINUTES = 15

WRONG_SENTENCE = "The email or password is wrong."
DISABLED_SENTENCE = "This account is disabled. Ask an administrator."
NO_PERMISSION_SENTENCE = "You do not have permission to do this."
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


def load_permission_catalogue() -> dict:
    with open(settings.PERMISSIONS_FILE, encoding="utf-8") as file:
        return json.load(file)


def require_permission(permission: str):
    """Put this on a route method. The server refuses, even if the screen hides the button."""

    def decorator(method):
        @functools.wraps(method)
        def wrapper(self, request, *args, **kwargs):
            if permission not in AccountQueryService.permissions_for(request.user.id):
                raise PermissionDenied(NO_PERMISSION_SENTENCE)
            return method(self, request, *args, **kwargs)

        return wrapper

    return decorator
