import os
import uuid

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from activity.mutation import ActivityMutationService
from cases.models import Case
from cases.utils import assert_case_open

from processing.mutation import queue_processing

from .files import (
    IMAGE_MAX_BYTES,
    TEXT_FILE_MAX_BYTES,
    VIDEO_MAX_BYTES,
    FileTooLarge,
    NotAVideo,
    StagedFile,
    VideoInfo,
    VideoToolsMissing,
    probe_video,
    video_extension,
    relative_path,
    safe_absolute_path,
    sha256_of_text,
    sniff_image,
    stage_upload,
)
from .models import Camera, Evidence, EvidenceKind
from .utils import EVIDENCE_ENTITY, TEXT_KINDS, AlreadyWithdrawn, DuplicateEvidence


class EvidenceMutationService:
    @staticmethod
    def create(actor_id, case: Case, data: dict) -> Evidence:
        kind = data["kind"]
        upload = data.get("file")
        staged: StagedFile | None = None
        text = data.get("text", "")
        extension = ""
        video: VideoInfo | None = None

        # A photo or scan of a paper statement is kept as the original; the words are read from it later.
        is_scan = (
            kind == EvidenceKind.STATEMENT
            and upload is not None
            and upload.name.lower().endswith((".jpg", ".jpeg", ".png"))
        )
        if upload is not None:
            limit = IMAGE_MAX_BYTES if is_scan else {
                EvidenceKind.IMAGE: IMAGE_MAX_BYTES, EvidenceKind.VIDEO: VIDEO_MAX_BYTES,
            }.get(kind, TEXT_FILE_MAX_BYTES)
            try:
                staged = stage_upload(upload, limit)
            except FileTooLarge:
                raise ValidationError({"detail": "That file is too large."})
            if kind == EvidenceKind.IMAGE or is_scan:
                extension = sniff_image(staged.head) or ""
                if not extension:
                    staged.path.unlink(missing_ok=True)
                    raise ValidationError({"detail": "That is not a real JPG or PNG picture."})
            elif kind == EvidenceKind.VIDEO:
                try:
                    video = probe_video(staged.path)  # ffprobe must be able to read it
                except NotAVideo:
                    staged.path.unlink(missing_ok=True)
                    raise ValidationError({"detail": "That is not a video the server can read."})
                except VideoToolsMissing:
                    staged.path.unlink(missing_ok=True)
                    raise ValidationError({"detail": "The server cannot read videos right now. Ask an administrator."})
                extension = video_extension(upload.name)
            else:  # a .txt file holding text
                try:
                    text = staged.path.read_bytes().decode("utf-8")
                except UnicodeDecodeError:
                    staged.path.unlink(missing_ok=True)
                    raise ValidationError({"detail": "The text file could not be read. Save it as UTF-8 text."})
                extension = "txt"
        sha256 = staged.sha256 if staged else sha256_of_text(text)
        size = staged.size if staged else len(text.encode("utf-8"))

        evidence_id = uuid.uuid4()
        final_path = None
        try:
            with transaction.atomic():
                locked = Case.objects.select_for_update().get(id=case.id)
                assert_case_open(locked)  # a closed case cannot take new evidence
                camera = None
                if data.get("camera_id"):
                    camera = Camera.objects.filter(id=data["camera_id"], case_id=case.id).first()
                    if camera is None:
                        raise ValidationError({"detail": "That camera is not in this case."})
                existing = Evidence.objects.filter(case_id=case.id, sha256=sha256, withdrawn_at__isnull=True).first()
                if existing:
                    raise DuplicateEvidence(existing)

                relative = relative_path(case.id, evidence_id, extension) if staged else ""
                item = Evidence.objects.create(
                    id=evidence_id,
                    case_id=case.id,
                    kind=kind,
                    title=data["title"].strip(),
                    camera=camera,
                    file_path=relative,
                    original_name=(upload.name[:255] if upload is not None else ""),
                    sha256=sha256,
                    size_bytes=size,
                    recorded_at=data.get("recorded_at"),
                    text=text if kind in TEXT_KINDS else "",
                    witness_label=data.get("witness_label", "").strip(),
                    duration_seconds=video.duration if video else None,
                    video_width=video.width if video else None,
                    video_height=video.height if video else None,
                    uploaded_by_id=actor_id,
                )
                if staged:
                    final_path = safe_absolute_path(relative)
                    final_path.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(staged.path, final_path)  # the original is never changed after this
                ActivityMutationService.record(
                    actor_id, "evidence.uploaded", EVIDENCE_ENTITY, item.id,
                    f"Added {kind.replace('_', ' ')} evidence to case {case.reference}",
                    case_id=case.id,
                )
                queue_processing(item.id)  # the worker starts after the row is saved
        except IntegrityError:
            # Two identical uploads at the same moment: the database let only one through.
            cleanup(staged, final_path)
            existing = Evidence.objects.filter(case_id=case.id, sha256=sha256, withdrawn_at__isnull=True).first()
            if existing:
                raise DuplicateEvidence(existing)
            raise
        except BaseException:
            cleanup(staged, final_path)
            raise
        return item

    @staticmethod
    def record_opened(actor_id, item: Evidence) -> None:
        # Opening or downloading evidence is itself written to the log.
        ActivityMutationService.record(
            actor_id, "evidence.opened", EVIDENCE_ENTITY, item.id,
            f"Opened {item.kind.replace('_', ' ')} evidence", case_id=item.case_id,
        )

    @staticmethod
    def withdraw(actor_id, case: Case, evidence_id, reason: str) -> Evidence:
        with transaction.atomic():
            locked = Case.objects.select_for_update().get(id=case.id)
            assert_case_open(locked)
            item = Evidence.objects.select_for_update().get(id=evidence_id, case_id=case.id)
            if item.withdrawn_at:
                raise AlreadyWithdrawn()
            item.withdrawn_at = timezone.now()
            item.withdrawn_by_id = actor_id
            item.withdraw_reason = reason.strip()
            item.save(update_fields=["withdrawn_at", "withdrawn_by", "withdraw_reason"])
            ActivityMutationService.record(
                actor_id, "evidence.withdrawn", EVIDENCE_ENTITY, item.id,
                f"Withdrew evidence from case {case.reference}: {item.withdraw_reason}",
                case_id=case.id,
            )
        return item

    @staticmethod
    def create_camera(actor_id, case: Case, data: dict) -> Camera:
        with transaction.atomic():
            locked = Case.objects.select_for_update().get(id=case.id)
            assert_case_open(locked)
            camera = Camera.objects.create(case_id=case.id, **data)
            ActivityMutationService.record(
                actor_id, "camera.created", "camera", camera.id,
                f"Added a camera to case {case.reference}", case_id=case.id,
            )
        return camera


def cleanup(staged: StagedFile | None, final_path) -> None:
    """If anything fails, leave no half-saved file behind."""
    if staged:
        staged.path.unlink(missing_ok=True)
    if final_path:
        final_path.unlink(missing_ok=True)
