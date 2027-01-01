import hashlib
from pathlib import Path

from rest_framework import status
from rest_framework.exceptions import APIException

from .models import ModelVersion

CHANGED_SENTENCE = (
    "The {name} file on this computer is not the one registered as {version}. "
    "Put the right file back, or open Model versions and register the new one."
)


class ModelFileChanged(Exception):
    """A model file is not the one that was registered. The worker stops with this sentence instead of using it."""


class NeedsConfirmation(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Please confirm."
    default_code = "needs_confirmation"


_seen: dict[str, tuple[tuple, str]] = {}


def hash_of(path) -> str:
    """SHA-256 of a file, or of every file in a folder (names and contents). Empty if nothing is there.
    Remembered until a file's size or time changes, so a big model is read once, not on every call."""
    if not path:
        return ""
    root = Path(path)
    if root.is_dir():
        files = sorted(p for p in root.rglob("*") if p.is_file())
    elif root.is_file():
        files = [root]
    else:
        return ""
    stamp = tuple((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in files)
    kept = _seen.get(str(root))
    if kept and kept[0] == stamp:
        return kept[1]
    digest = hashlib.sha256()
    for p in files:
        if root.is_dir():
            digest.update(str(p.relative_to(root)).encode())
        with p.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    _seen[str(root)] = (stamp, digest.hexdigest())
    return digest.hexdigest()


def file_state(model: str, path) -> str:
    """ok, changed, missing, no_file (a model with no file) or not_registered."""
    active = ModelVersion.objects.filter(model=model, active=True).first()
    if active is None:
        return "not_registered"
    if not active.file_hash:
        return "no_file"
    found = hash_of(path)
    if not found:
        return "missing"
    return "ok" if found == active.file_hash else "changed"


def assert_intact(model: str, path, name: str) -> None:
    """Call before loading a model file. A file that is not the registered one stops the work with a clear sentence."""
    state = file_state(model, path)
    if state in ("changed", "missing"):
        active = ModelVersion.objects.get(model=model, active=True)
        raise ModelFileChanged(CHANGED_SENTENCE.format(name=name, version=active.version))


def is_intact(model: str, path) -> bool:
    """For models that have a safe fallback (M5, M6): False means use the fallback."""
    return file_state(model, path) not in ("changed", "missing")
