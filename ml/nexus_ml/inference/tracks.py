"""Turn per-frame detections of a video into tracks. Pure Python: no models, no files, easy to test.

A track is one object followed across the frames of ONE video. Two tracks are two tracks, even
if they look the same: NexusAI never says they are the same person.
"""
from collections import Counter

BAGS = {"backpack", "handbag", "suitcase"}
MAX_SAMPLES = 30  # boxes kept per track, spread over its life (never one row per frame)


def inside(small, big) -> float:
    """The share of the small box that lies inside the big box (0 to 1)."""
    ix1, iy1 = max(small[0], big[0]), max(small[1], big[1])
    ix2, iy2 = min(small[2], big[2]), min(small[3], big[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area = (small[2] - small[0]) * (small[3] - small[1])
    return inter / area if area > 0 else 0.0


def direction_of(first, last, width: int) -> str:
    """Where the object went in the picture, from where its track starts and ends."""
    cx = lambda b: (b[0] + b[2]) / 2
    area = lambda b: max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
    moved = (cx(last) - cx(first)) / max(1, width)
    if moved > 0.15:
        return "left to right"
    if moved < -0.15:
        return "right to left"
    growth = area(last) / area(first)
    if growth > 1.5:
        return "towards the camera"
    if growth < 0.67:
        return "away from the camera"
    return "staying in one place"


def _spread(items: list, count: int) -> list:
    if len(items) <= count:
        return items
    step = (len(items) - 1) / (count - 1)
    return [items[round(i * step)] for i in range(count)]


def build_tracks(frames, width: int, height: int, min_seconds: float = 1.0) -> list[dict]:
    """frames: [(seconds, [(track_id, object_class, confidence, [x1, y1, x2, y2]), ...]), ...]"""
    raw: dict = {}
    for seconds, found in frames:
        for track_id, object_class, confidence, box in found:
            raw.setdefault(track_id, []).append((seconds, object_class, confidence, box))

    tracks = []
    for track_id, rows in raw.items():
        rows.sort(key=lambda r: r[0])
        start, end = rows[0][0], rows[-1][0]
        if end - start < min_seconds:  # a flicker, not a pass in front of the camera
            continue
        object_class = Counter(r[1] for r in rows).most_common(1)[0][0]
        confidences = sorted(r[2] for r in rows)
        tracks.append({
            "track_id": track_id,
            "object_class": object_class,
            "start": start,
            "end": end,
            "confidence": round(sum(confidences) / len(confidences), 4),
            "direction": direction_of(rows[0][3], rows[-1][3], width),
            "samples": [[round(r[0], 2), *[round(float(v), 1) for v in r[3]]] for r in _spread(rows, MAX_SAMPLES)],
            "width": width,
            "height": height,
            "holder": None,
            "_rows": rows,
        })

    # A bag belongs to a person when its box sits inside theirs for most of the bag's track.
    people = [t for t in tracks if t["object_class"] == "person"]
    for bag in (t for t in tracks if t["object_class"] in BAGS):
        best, best_share = None, 0.5
        for person in people:
            person_boxes = {r[0]: r[3] for r in person["_rows"]}
            together = [inside(r[3], person_boxes[r[0]]) >= 0.5 for r in bag["_rows"] if r[0] in person_boxes]
            share = sum(together) / len(bag["_rows"])
            if together and share >= best_share:
                best, best_share = person["track_id"], share
        bag["holder"] = best
    for t in tracks:
        del t["_rows"]
    tracks.sort(key=lambda t: (t["start"], str(t["track_id"])))
    return tracks
