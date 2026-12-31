"""Hashing, type checks and safe paths for evidence files."""

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

IMAGE_MAX_BYTES = 25 * 1024 * 1024
TEXT_FILE_MAX_BYTES = 1024 * 1024


class FileTooLarge(Exception):
    pass


@dataclass(frozen=True)
class StagedFile:
    path: Path  # a temporary copy, until the evidence row is saved
    sha256: str
    size: int
    head: bytes  # the first bytes, used to check the real type


def evidence_root() -> Path:
    return Path(settings.EVIDENCE_ROOT)


def stage_upload(upload, max_bytes: int) -> StagedFile:
    """Write the upload to a temporary file and hash it while it is written."""
    staging = evidence_root() / ".staging"
    staging.mkdir(parents=True, exist_ok=True)
    temporary = staging / f"{uuid.uuid4().hex}.part"
    digest = hashlib.sha256()
    size = 0
    head = b""
    try:
        with open(temporary, "wb") as out:
            for chunk in upload.chunks():
                size += len(chunk)
                if size > max_bytes:
                    raise FileTooLarge()
                if len(head) < 16:
                    head += chunk[: 16 - len(head)]
                digest.update(chunk)
                out.write(chunk)
    except BaseException:
        temporary.unlink(missing_ok=True)  # an upload that fails saves nothing
        raise
    return StagedFile(temporary, digest.hexdigest(), size, head)


def sniff_image(head: bytes) -> str | None:
    """The real type, from the first bytes. The file name is not trusted."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    return None


def sha256_of_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def relative_path(case_id, evidence_id, extension: str) -> str:
    return f"{case_id}/{evidence_id}.{extension}"


def safe_absolute_path(relative: str) -> Path:
    """Only paths inside the evidence folder can ever be opened."""
    root = evidence_root().resolve()
    absolute = (root / relative).resolve()
    if root not in absolute.parents:
        raise ValueError("Path is outside the evidence folder.")
    return absolute
