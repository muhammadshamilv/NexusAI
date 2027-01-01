from rest_framework import status
from rest_framework.exceptions import APIException

from .models import Case, CaseStatus

CASE_ENTITY = "case"
CASE_CLOSED_SENTENCE = "This case is closed. Reopen it before changing it."


class CaseClosed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = CASE_CLOSED_SENTENCE
    default_code = "case_closed"


class CaseArchived(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This case is archived. Restore it before changing it."
    default_code = "case_archived"


def assert_case_open(case: Case) -> None:
    if case.archived_at is not None:
        raise CaseArchived()
    if case.status == CaseStatus.CLOSED:
        raise CaseClosed()


def format_reference(year: int, number: int) -> str:
    return f"NX-{year}-{number:04d}"


def number_from_reference(reference: str) -> int:
    return int(reference.rsplit("-", 1)[1])


def to_case_summary(case: Case) -> dict:
    return {
        "id": str(case.id),
        "reference": case.reference,
        "title": case.title,
        "category": case.category,
        "scene_name": case.scene_name,
        "status": case.status,
        "archived": case.archived_at is not None,
        "incident_start": case.incident_start,
    }


def to_case_detail(case: Case) -> dict:
    return {
        **to_case_summary(case),
        "scene_latitude": case.scene_latitude,
        "scene_longitude": case.scene_longitude,
        "incident_end": case.incident_end,
        "created_at": case.created_at,
        "updated_at": case.updated_at,
    }


class LastLead(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A case must keep at least one lead."
    default_code = "last_lead"


def to_member(member) -> dict:
    return {
        "user_id": str(member.user_id),
        "name": member.user.name,
        "email": member.user.email,
        "is_lead": member.is_lead,
        "role": member.user.role.name if member.user.role else None,
    }
