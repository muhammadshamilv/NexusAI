"""The only place where the server meets the models in ml/. The web server never imports this file;
the worker does. Tests replace these two functions, so they never need a GPU or a model file."""

import sys

from django.conf import settings


def _check(model: str, path, name: str) -> None:
    """Refuse a model file that is not the registered one. Imported here so this file loads before Django is ready."""
    from registry.utils import assert_intact

    assert_intact(model, path, name)


def _ml():
    if str(settings.ML_ROOT) not in sys.path:
        sys.path.insert(0, str(settings.ML_ROOT))


def read_statement(text: str) -> list[dict]:
    _ml()
    _check("statement_reader", settings.M4_MODEL_DIR, "statement reader (M4)")
    from nexus_ml.inference.m4 import extract_spans

    spans = extract_spans(text, str(settings.M4_MODEL_DIR))
    return [
        {"tag": s.tag, "text": s.text, "start": s.start, "end": s.end, "confidence": s.confidence}
        for s in spans
    ]


def detect_picture(image_path: str) -> dict:
    _ml()
    _check("detector", settings.M1_WEIGHTS, "object detector (M1)")
    from nexus_ml.inference.m1 import detect_picture as detect

    result = detect(image_path, str(settings.M1_WEIGHTS))
    try:  # colours are an extra: if reading them fails, the boxes are still kept
        from nexus_ml.inference.colours import read_picture_colours

        colours = read_picture_colours(image_path, [(d.object_class, list(d.box)) for d in result.detections])
    except Exception:
        colours = [{} for _ in result.detections]
    return {
        "width": result.width,
        "height": result.height,
        "detections": [
            {"object_class": d.object_class, "confidence": d.confidence, "box": list(d.box), "on_person": d.on_person,
             "colours": colours[i]}
            for i, d in enumerate(result.detections)
        ],
    }


def read_video(video_path: str) -> dict:
    _ml()
    _check("detector", settings.M1_WEIGHTS, "object detector (M1)")
    from nexus_ml.inference.m1_video import read_video as read

    return read(
        video_path, str(settings.M1_WEIGHTS), sample_fps=settings.VIDEO_SAMPLE_FPS,
        conf=settings.VIDEO_CONF, imgsz=settings.VIDEO_IMGSZ, bag_conf=settings.VIDEO_BAG_CONF,
    )


def read_picture_text(image_path: str) -> str:
    _ml()
    from nexus_ml.inference.ocr import read_picture_text as read

    return read(image_path)


def embed_people(crops: list) -> list[list[float]]:
    """Numbers for each cut-out person (M3). Runs on the worker."""
    _ml()
    from nexus_ml.inference.siglip import embed_images

    return embed_images(crops)


def embed_sentence(text: str) -> list[float]:
    _ml()
    from nexus_ml.inference.siglip import embed_text

    return embed_text(text)
