"""Turn the person's colour checks into a small file of numbers for training the colour reader.

For each checked colour it looks at the same crop the person saw, counts the colour names in it and
measures brightness. Only numbers are written: no pictures, no faces, no file names, no case names.
The file goes into the git-ignored data/ folder.
"""
import json
import sys
from pathlib import Path

import numpy as np
from django.conf import settings
from django.core.management.base import BaseCommand

from colourcheck.models import ColourCheck, Verdict
from evidence.files import evidence_root, safe_absolute_path

KIND_FOR_PART = {"upper_colour": "upper", "lower_colour": "lower", "colour": None}


def kind_for(object_class: str, part: str) -> str:
    if part == "upper_colour":
        return "upper"
    if part == "lower_colour":
        return "lower"
    return "bag" if object_class in {"backpack", "handbag", "suitcase"} else "vehicle"


def best_box(box: dict):
    """The biggest box of a track (time in seconds, x1, y1, x2, y2), or the box of a picture."""
    if box.get("samples"):
        s = max(box["samples"], key=lambda s: (s[3] - s[1]) * (s[4] - s[2]))
        return s[0], s[1:5]
    if box.get("x1") is not None:
        return 0.0, [box["x1"], box.get("y1", 0), box.get("x2", 0), box.get("y2", 0)]
    return None


def grab_frame(path: Path, seconds: float, is_video: bool):
    import cv2

    if not is_video:
        return cv2.imread(str(path))
    capture = cv2.VideoCapture(str(path))
    try:
        capture.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
        ok, frame = capture.read()
        return frame if ok else None
    finally:
        capture.release()


def features_for(frame, box, kind, colours_module):
    """Colour-name shares (same rules as the reader) plus brightness and saturation numbers.
    Also the same numbers after two kinds of white balance, so they can be compared fairly."""
    out = one_set(frame, box, kind, colours_module)
    if out is None:
        return None
    for name, how in (("wb_mean", "mean"), ("wb_median", "median")):
        balanced = one_set(colours_module.white_balance(frame, how), box, kind, colours_module)
        out[name] = {"shares": balanced["shares"], "v_p50": balanced["v_p50"]} if balanced else None
    return out


def one_set(frame, box, kind, colours_module):
    import cv2

    x1, y1, x2, y2 = box
    top, bottom, left, right = colours_module.REGIONS[kind]
    h, w = y2 - y1, x2 - x1
    ry1, ry2 = max(0, int(y1 + top * h)), int(y1 + bottom * h)
    rx1, rx2 = max(0, int(x1 + left * w)), int(x1 + right * w)
    crop = frame[ry1:ry2, rx1:rx2]
    if crop.size == 0 or crop.shape[0] * crop.shape[1] < colours_module.MIN_PIXELS:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(float)
    counts = np.bincount(colours_module.name_pixels(hsv), minlength=len(colours_module.COLOURS))
    v, s = hsv[:, 2], hsv[:, 1]
    frame_v = float(cv2.cvtColor(cv2.resize(frame, (160, 90)), cv2.COLOR_BGR2HSV)[:, :, 2].mean())
    return {
        "shares": [round(float(x), 4) for x in counts / counts.sum()],
        "v_p10": float(np.percentile(v, 10)), "v_p50": float(np.percentile(v, 50)), "v_p90": float(np.percentile(v, 90)),
        "s_mean": float(s.mean()), "s_p90": float(np.percentile(s, 90)),
        "frame_v": frame_v, "box_height_share": round(float(h) / frame.shape[0], 4),
        "pixels": int(crop.shape[0] * crop.shape[1]),
    }


class Command(BaseCommand):
    help = "Write data/colour_features.json: numbers from the crops a person has checked (no pictures)."

    def add_arguments(self, parser):
        parser.add_argument("--out", default=str(evidence_root().parent / "colour_features.json"))

    def handle(self, *args, out, **options):
        if str(settings.ML_ROOT) not in sys.path:
            sys.path.insert(0, str(settings.ML_ROOT))
        from nexus_ml.inference import colours

        newest = {}  # one answer per item and part: the newest wins
        for check in ColourCheck.objects.select_related("observation", "evidence").order_by("created_at"):
            newest[(str(check.observation_id or check.id), check.part)] = check

        rows, skipped, groups = [], {"unclear": 0, "no_item": 0, "no_frame": 0, "too_small": 0}, {}
        for check in newest.values():
            if check.verdict == Verdict.UNCLEAR:
                skipped["unclear"] += 1
                continue
            obs, ev = check.observation, check.evidence
            shot = best_box(obs.box) if obs and obs.box else None
            if obs is None or ev is None or not ev.file_path or shot is None:
                skipped["no_item"] += 1
                continue
            label = check.read_value if check.verdict == Verdict.RIGHT else check.correct_value
            is_video = ev.kind == "video"
            frame = grab_frame(safe_absolute_path(ev.file_path), shot[0], is_video)
            if frame is None:
                skipped["no_frame"] += 1
                continue
            kind = kind_for(check.object_class, check.part)
            numbers = features_for(frame, shot[1], kind, colours)
            if numbers is None:
                skipped["too_small"] += 1
                continue
            video_group = groups.setdefault(str(ev.id), len(groups))      # 0, 1, 2... never the real id
            track_group = groups.setdefault(str(obs.id), len(groups))
            rows.append({
                "label": label, "read": check.read_value, "part": check.part, "object": check.object_class,
                "source": video_group, "track": track_group, "is_video": is_video, **numbers,
            })

        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps({"colours": colours.COLOURS, "rows": rows}))
        self.stdout.write(f"Wrote {len(rows)} checked crops to {out}")
        self.stdout.write("Left out: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in skipped.items()))
