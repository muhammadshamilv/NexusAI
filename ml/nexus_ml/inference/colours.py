"""M2, version 1: read colours from the pixels of a person, a vehicle or a bag.

This is the brief's "baseline" (a colour histogram with fixed rules), not a trained network. It needs
no dataset. Every pixel is given one colour name from shared/taxonomy.json, the names are counted,
and the most common one wins only if it is clearly the most common. Otherwise the answer is
"mixed" or "unknown". It never guesses.

Honest limits: it reads the colour of the pixels, so shadows, bright sunlight and a busy background
change the answer. Black-and-white (night-vision) video carries no colour, so every colour there is
"unknown".
"""
import numpy as np

COLOURS = ["black", "blue", "brown", "green", "grey", "orange", "pink", "purple", "red", "white", "yellow"]

MIN_PIXELS = 150          # a region smaller than this is too small to judge
MIN_SHARE = 0.45          # the top colour must cover at least this share, or the answer is "mixed"
BEST_CROPS = 5            # crops read per track, then averaged (brief A7.5)
MONOCHROME_SHARE = 0.01   # below this share of coloured pixels, a video is black and white
# Measured on 65 crops a person checked: in the test videos, "white" things were recorded as mid-grey
# (median brightness 106-141) because of dim light. A plain grey region at least this bright is
# called white. With honest leave-one-out testing this moved 42 right to 47 right of 65. It was
# learned mostly from one video, so it is re-measured whenever more checks are made.
WHITE_IF_GREY_AT = 124

# White balance: some videos have a colour cast (a blue tint makes white and black cars look blue).
# "Grey world" assumes a whole scene averages to grey and shifts each colour channel to make it so.
# It is OFF until it has been measured on checked crops and shown to help.
WHITE_BALANCE = False
MAX_GAIN = 1.6            # never change a channel by more than this, so odd scenes are not wrecked


def white_balance(bgr: np.ndarray, how: str = "mean") -> np.ndarray:
    """Remove a colour cast from a whole frame. how: "mean" or "median" of each channel."""
    channels = bgr.reshape(-1, 3).astype(np.float32)
    level = channels.mean(axis=0) if how == "mean" else np.median(channels, axis=0)
    level = np.maximum(level, 1.0)
    gain = np.clip(level.mean() / level, 1 / MAX_GAIN, MAX_GAIN)
    return np.clip(bgr.astype(np.float32) * gain, 0, 255).astype(np.uint8)

# Where to look inside a box (fractions of its height and width): the body, not the background.
REGIONS = {
    "upper": (0.18, 0.50, 0.25, 0.75),   # a person's top: (top, bottom, left, right)
    "lower": (0.52, 0.88, 0.25, 0.75),   # trousers
    "vehicle": (0.35, 0.85, 0.15, 0.85),  # the body of a car, not the roof glass or the road
    "bag": (0.15, 0.85, 0.15, 0.85),
}


def name_pixels(hsv: np.ndarray) -> np.ndarray:
    """hsv: (n, 3) array in OpenCV units (H 0-179, S 0-255, V 0-255). Returns an index into COLOURS."""
    h, s, v = hsv[:, 0].astype(int), hsv[:, 1].astype(int), hsv[:, 2].astype(int)
    index = {name: i for i, name in enumerate(COLOURS)}
    out = np.full(len(hsv), index["grey"])

    dark = v < 45
    plain = (s < 50) & ~dark                       # almost no colour: black, grey or white by brightness
    out[plain & (v < 75)] = index["black"]
    out[plain & (v >= 75) & (v <= 170)] = index["grey"]
    out[plain & (v > 170)] = index["white"]
    out[dark] = index["black"]

    coloured = ~dark & ~plain
    red = coloured & ((h < 8) | (h >= 172))
    orange = coloured & (h >= 8) & (h < 19)
    yellow = coloured & (h >= 19) & (h < 34)
    green = coloured & (h >= 34) & (h < 85)
    blue = coloured & (h >= 85) & (h < 128)
    purple = coloured & (h >= 128) & (h < 150)
    pink = coloured & (h >= 150) & (h < 172)

    out[red] = index["red"]
    out[red & (v < 90)] = index["brown"]
    out[orange] = index["orange"]
    out[orange & (v < 150)] = index["brown"]
    out[yellow] = index["yellow"]
    out[yellow & (v < 140)] = index["brown"]
    out[green] = index["green"]
    out[blue] = index["blue"]
    out[purple] = index["purple"]
    out[pink] = index["pink"]
    out[pink & (v < 160)] = index["purple"]
    return out


def region_counts(bgr: np.ndarray, box, kind: str) -> np.ndarray | None:
    """Count colour names in one part of a box. bgr: the whole frame. Returns counts per colour, or None."""
    found = region_stats(bgr, box, kind)
    return None if found is None else found[0]


def region_stats(bgr: np.ndarray, box, kind: str):
    """(counts per colour, median brightness) for one part of a box, or None if it is too small."""
    import cv2

    x1, y1, x2, y2 = box
    height, width = y2 - y1, x2 - x1
    top, bottom, left, right = REGIONS[kind]
    ry1, ry2 = int(y1 + top * height), int(y1 + bottom * height)
    rx1, rx2 = int(x1 + left * width), int(x1 + right * width)
    ry1, rx1 = max(0, ry1), max(0, rx1)
    crop = bgr[ry1:ry2, rx1:rx2]
    if crop.size == 0 or crop.shape[0] * crop.shape[1] < MIN_PIXELS:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    return np.bincount(name_pixels(hsv), minlength=len(COLOURS)), float(np.median(hsv[:, 2]))


def decide(total: np.ndarray | None, brightness: float | None = None) -> dict:
    """Turn summed counts into one answer: {"value": "blue", "confidence": 0.71}.
    brightness: the median brightness of the region, used only to tell light grey (white) from grey."""
    if total is None or total.sum() < MIN_PIXELS:
        return {"value": "unknown", "confidence": 0.0}
    shares = total / total.sum()
    best = int(shares.argmax())
    if shares[best] >= MIN_SHARE:
        value = COLOURS[best]
        if value == "grey" and brightness is not None and brightness >= WHITE_IF_GREY_AT:
            value = "white"
        return {"value": value, "confidence": round(float(shares[best]), 3)}
    return {"value": "mixed", "confidence": round(float(1 - shares[best]), 3)}


def coloured_share(bgr: np.ndarray) -> float:
    """The share of a whole frame that has real colour. Near zero means black-and-white video."""
    import cv2

    small = cv2.resize(bgr, (160, 90))
    saturation = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[:, :, 1]
    return float((saturation > 40).mean())


def pick_samples(samples: list, count: int = BEST_CROPS) -> list:
    """Choose up to `count` boxes from a track's samples: the biggest ones, spread over its life.
    samples: [[seconds, x1, y1, x2, y2], ...]"""
    if len(samples) <= count:
        return samples
    chunks = np.array_split(np.arange(len(samples)), count)
    area = lambda s: (s[3] - s[1]) * (s[4] - s[2])
    return [samples[max(chunk, key=lambda i: area(samples[i]))] for chunk in chunks if len(chunk)]


def kinds_for(object_class: str) -> dict:
    """Which parts of the box to read, and what to call each answer."""
    if object_class == "person":
        return {"upper": "upper_colour", "lower": "lower_colour"}
    if object_class in {"backpack", "handbag", "suitcase"}:
        return {"bag": "colour"}
    return {"vehicle": "colour"}  # car, bus, truck, motorcycle, bicycle


def add_colours(video_path: str, tracks: list[dict], source_fps: float) -> dict:
    """Read colours for every track, in one more pass over the video. Adds track["colours"].
    Returns a small report: {"monochrome": bool, "frames_used": int}."""
    import cv2

    wanted: dict[int, list] = {}  # frame number -> [(track index, box)]
    for position, track in enumerate(tracks):
        for s in pick_samples(track["samples"]):
            wanted.setdefault(round(s[0] * source_fps), []).append((position, s[1:5]))
    if not wanted:
        return {"monochrome": False, "frames_used": 0}

    totals = [{kind: None for kind in kinds_for(t["object_class"])} for t in tracks]
    lights = [{kind: [] for kind in kinds_for(t["object_class"])} for t in tracks]
    shares, last = [], max(wanted)
    capture = cv2.VideoCapture(video_path)
    try:
        index = 0
        while index <= last and capture.grab():
            if index in wanted:
                ok, frame = capture.retrieve()
                if ok:
                    shares.append(coloured_share(frame))
                    if WHITE_BALANCE:
                        frame = white_balance(frame)
                    for position, box in wanted[index]:
                        for kind in totals[position]:
                            found = region_stats(frame, box, kind)
                            if found is not None:
                                counts = found[0]
                                lights[position][kind].append(found[1])
                                totals[position][kind] = counts if totals[position][kind] is None else totals[position][kind] + counts
            index += 1
    finally:
        capture.release()

    monochrome = bool(shares) and float(np.median(shares)) < MONOCHROME_SHARE
    for track, found, light in zip(tracks, totals, lights):
        names = kinds_for(track["object_class"])
        track["colours"] = {
            names[kind]: (
                {"value": "unknown", "confidence": 0.0} if monochrome
                else decide(counts, float(np.mean(light[kind])) if light[kind] else None)
            )
            for kind, counts in found.items()
        }
    return {"monochrome": monochrome, "frames_used": len(shares)}


def read_picture_colours(image_path: str, items: list) -> list[dict]:
    """Colours for each box in one picture. items: [(object_class, [x1, y1, x2, y2]), ...].
    Returns one dict per item, like {"upper_colour": {"value": "blue", "confidence": 0.8}, ...}."""
    import cv2

    frame = cv2.imread(image_path)
    if frame is None:
        return [{} for _ in items]
    monochrome = coloured_share(frame) < MONOCHROME_SHARE
    if WHITE_BALANCE:
        frame = white_balance(frame)
    answers = []
    for object_class, box in items:
        names = kinds_for(object_class)
        answers.append({
            names[kind]: (
                {"value": "unknown", "confidence": 0.0} if monochrome
                else decide(*_counts_and_light(frame, box, kind))
            )
            for kind in names
        })
    return answers


def _counts_and_light(frame, box, kind):
    found = region_stats(frame, box, kind)
    return (None, None) if found is None else found
