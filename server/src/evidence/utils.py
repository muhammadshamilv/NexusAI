from rest_framework import status
from rest_framework.exceptions import APIException

from .models import Evidence

EVIDENCE_ENTITY = "evidence"
TEXT_KINDS = {"statement", "report", "note", "vehicle_info"}


class DuplicateEvidence(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "duplicate_evidence"

    def __init__(self, existing: Evidence):
        super().__init__(
            {
                "detail": f"This is already in the case as '{existing.title}'.",
                "existing_id": str(existing.id),
            }
        )


class AlreadyWithdrawn(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This evidence is already withdrawn."
    default_code = "already_withdrawn"


def to_evidence_summary(item: Evidence) -> dict:
    return {
        "id": str(item.id),
        "kind": item.kind,
        "title": item.title,
        "status": item.status,
        "status_message": item.status_message,
        "size_bytes": item.size_bytes,
        "sha256": item.sha256,
        "recorded_at": item.recorded_at,
        "witness_label": item.witness_label,
        "camera_id": str(item.camera_id) if item.camera_id else None,
        "has_file": bool(item.file_path),
        "duration_seconds": item.duration_seconds,
        "video_width": item.video_width,
        "video_height": item.video_height,
        "playable": bool(item.playable_path),
        "withdrawn": item.withdrawn_at is not None,
        "created_at": item.created_at,
        "facts": item.facts,
    }


def to_evidence_detail(item: Evidence) -> dict:
    return {
        **to_evidence_summary(item),
        "original_name": item.original_name,
        "text": item.text,
        "withdrawn_at": item.withdrawn_at,
        "withdraw_reason": item.withdraw_reason,
    }


def to_camera(camera) -> dict:
    return {
        "id": str(camera.id),
        "name": camera.name,
        "place": camera.place,
        "latitude": camera.latitude,
        "longitude": camera.longitude,
        "clock_correction_seconds": camera.clock_correction_seconds,
    }
