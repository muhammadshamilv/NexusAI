"""Hashing, type checks and safe paths for evidence files."""

import hashlib
import json
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

IMAGE_MAX_BYTES = 25 * 1024 * 1024
TEXT_FILE_MAX_BYTES = 1024 * 1024
VIDEO_MAX_BYTES = 2 * 1024 * 1024 * 1024
VIDEO_EXTENSIONS = {"mp4", "mov", "mkv", "avi", "webm"}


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


class NotAVideo(Exception):
    pass


class VideoToolsMissing(Exception):
    pass


@dataclass(frozen=True)
class VideoInfo:
    duration: float
    width: int
    height: int
    codec: str


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise VideoToolsMissing(name)
    return found


def probe_video(path: Path) -> VideoInfo:
    """Ask ffprobe what the file really is. If it cannot read a video stream, it is not a video."""
    command = [
        _tool("ffprobe"), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height:format=duration",
        "-of", "json", str(path),
    ]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=60)
        data = json.loads(done.stdout or "{}")
        stream = data["streams"][0]
        duration = float(data["format"]["duration"])
        width, height = int(stream["width"]), int(stream["height"])
    except (subprocess.TimeoutExpired, ValueError, KeyError, IndexError, TypeError):
        raise NotAVideo()
    if done.returncode != 0 or duration <= 0 or width <= 0 or height <= 0:
        raise NotAVideo()
    return VideoInfo(duration, width, height, stream.get("codec_name", ""))


def video_extension(original_name: str) -> str:
    """Only used for the stored file name. The real type was already checked by ffprobe."""
    suffix = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    return suffix if suffix in VIDEO_EXTENSIONS else "mp4"


def make_playable_copy(source: Path, destination: Path, codec: str) -> None:
    """A separate H.264 copy that every browser plays and skips in. The original is left alone."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    if codec == "h264":
        video_args = ["-c:v", "copy"]  # already H.264: only re-wrap it, which is quick
    else:
        video_args = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    command = [_tool("ffmpeg"), "-y", "-v", "error", "-i", str(source), "-map", "0:v:0", "-map", "0:a:0?",
               *video_args, "-c:a", "aac", "-movflags", "+faststart", "-f", "mp4", str(temporary)]
    try:
        done = subprocess.run(command, capture_output=True, text=True)
        if done.returncode != 0:
            raise RuntimeError(done.stderr[-300:] or "ffmpeg failed")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
