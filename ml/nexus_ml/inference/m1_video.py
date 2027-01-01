"""M1 on a video: sample frames, detect, follow each object with ByteTrack, return tracks."""
from functools import lru_cache

from nexus_ml.inference.tracks import build_tracks

BAGS = {"backpack", "handbag", "suitcase"}
NINE = {"person", "backpack", "handbag", "suitcase", "bicycle", "car", "motorcycle", "bus", "truck"}


@lru_cache(maxsize=1)
def _load(weights: str):
    from ultralytics import YOLO

    return YOLO(weights)


def read_video(
    video_path: str, weights: str, sample_fps: float = 10.0, min_seconds: float = 1.0,
    conf: float = 0.4, imgsz: int = 640, bag_conf: float = 0.2,
) -> dict:
    # conf: how sure the model must be to keep a box (lower finds more, and more mistakes).
    # bag_conf: bags are small and hard to see, so they get a lower bar (they are only ever "possible").
    # imgsz: the size frames are shrunk to before detection (bigger finds small, far-away people).
    import cv2

    model = _load(str(weights))
    capture = cv2.VideoCapture(video_path)
    if not capture.isOpened():
        raise ValueError("The video could not be opened.")
    source_fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    width, height = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    step = max(1, round(source_fps / sample_fps))
    frames, index = [], 0
    try:
        while capture.grab():  # grab is cheap; only the frames we need are decoded
            if index % step == 0:
                ok, frame = capture.retrieve()
                if ok:
                    result = model.track(frame, persist=True, tracker="bytetrack.yaml", conf=min(conf, bag_conf), imgsz=imgsz, verbose=False)[0]
                    found = []
                    for box in result.boxes:
                        name = result.names[int(box.cls)]
                        bar = bag_conf if name in BAGS else conf
                        if name in NINE and box.id is not None and float(box.conf) >= bar:
                            found.append((int(box.id), name, float(box.conf), [float(v) for v in box.xyxy[0].tolist()]))
                    frames.append((index / source_fps, found))
            index += 1
    finally:
        capture.release()
    tracks = build_tracks(frames, width, height, min_seconds)
    try:  # colours are an extra: if reading them fails, the tracks are still kept
        from nexus_ml.inference.colours import add_colours

        colour_report = add_colours(video_path, tracks, source_fps)
    except Exception as error:
        colour_report = {"monochrome": False, "frames_used": 0, "error": f"{type(error).__name__}: {error}"[:200]}
    return {
        "width": width,
        "height": height,
        "frames_read": len(frames),
        "tracks": tracks,
        "colour_report": colour_report,
    }
