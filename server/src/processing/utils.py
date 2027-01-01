"""Small pure helpers for processing."""

from rest_framework import status
from rest_framework.exceptions import APIException

from registry.utils import ModelFileChanged

BAGS = {"backpack", "handbag", "suitcase"}


def inside(small: list[float], big: list[float]) -> float:
    """The share of the small box that lies inside the big box (0 to 1)."""
    ix1, iy1 = max(small[0], big[0]), max(small[1], big[1])
    ix2, iy2 = min(small[2], big[2]), min(small[3], big[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = (small[2] - small[0]) * (small[3] - small[1])
    return inter / area if area > 0 else 0.0


def person_carrying(bag_box: list[float], person_boxes: dict) -> object | None:
    """The key of the person whose box holds most of the bag (at least half), if any."""
    best, best_share = None, 0.5
    for key, box in person_boxes.items():
        share = inside(bag_box, box)
        if share >= best_share:
            best, best_share = key, share
    return best


class NothingReadable(Exception):
    """The picture of a paper statement had no writing the computer could read."""


def failure_sentence(error: BaseException) -> str:
    """A plain sentence for the screen. The technical reason goes to the run, not to the person."""
    if isinstance(error, NothingReadable):
        return "No writing could be read from this picture. Try a clearer, straighter photo, or type the statement."
    if isinstance(error, ModelFileChanged):
        return str(error)  # already a plain sentence: it says which file and what to do
    if isinstance(error, FileNotFoundError):
        return "A file the reader needs is missing. Ask an administrator."
    return "Reading this evidence failed. Try again, and tell an administrator if it keeps failing."


class NotFailed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Only evidence that failed can be tried again."
    default_code = "not_failed"
