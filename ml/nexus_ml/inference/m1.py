"""M1 object detector for one picture: file path in, plain list out. No Django, no database.

Uses the pretrained yolo26m with our pipeline (three sizes, then a closer look at each person
for bags). A bag is only ever "possible, low confidence": not finding one never means there is none.
"""
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Detection:
    object_class: str
    confidence: float
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    on_person: bool = False  # a bag found on a person in the closer look


@dataclass(frozen=True)
class PictureResult:
    width: int
    height: int
    detections: list[Detection]


@lru_cache(maxsize=1)
def _load(weights: str):
    from ultralytics import YOLO

    return YOLO(weights)


def detect_picture(image_path: str, weights: str) -> PictureResult:
    from PIL import Image

    from nexus_ml.m1.detect_full import detect

    model = _load(str(weights))
    image = Image.open(image_path).convert("RGB")
    found = detect(model, image)
    return PictureResult(
        width=image.size[0],
        height=image.size[1],
        detections=[
            Detection(d["cls"], round(d["conf"], 4), tuple(d["box"]), bool(d.get("on_person")))
            for d in found
        ],
    )
