import functools
import json
from datetime import datetime
from math import ceil

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied

from .models import User
from .query import AccountQueryService

LOCK_AFTER_FAILURES = 5
LOCK_MINUTES = 15

WRONG_SENTENCE = "The email or password is wrong."
DISABLED_SENTENCE = "This account is disabled. Ask an administrator."
PENDING_SENTENCE = "Your registration is waiting for an administrator to approve it. You can sign in once it is approved."
REJECTED_SENTENCE = "Your registration was not approved. You can register again."
BAD_CODE_SENTENCE = "That code is wrong or has expired. Ask an administrator for a new one."
REQUEST_RECEIVED_SENTENCE = "Your registration was submitted. An administrator will review it. You can sign in once it is approved."
NO_PERMISSION_SENTENCE = "You do not have permission to do this."
LOCKED_NOW_SENTENCE = "Too many wrong passwords. This account is locked for 15 minutes."


class EmailTaken(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "An account with that email already exists."
    default_code = "email_taken"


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
        "permissions": sorted(AccountQueryService.permissions_for(user.id)),
    }


def to_user_row(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "organisation": user.organisation,
        "requested_role": user.requested_role,
        "role_id": str(user.role_id) if user.role_id else None,
        "role": user.role.name if user.role else None,
        "status": user.status,
        "created_at": user.created_at,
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
