"""Write the people you described to data/people/: a labels file and one small picture per person.

The pictures are cut out on your own computer and stay in the git-ignored data/ folder. Only the
labels file and the results numbers are ever sent anywhere.
"""
import json
from pathlib import Path

from django.core.management.base import BaseCommand

from evidence.files import evidence_root, safe_absolute_path
from peoplelabel.query import newest_labels

MAX_SIDE = 384


def best_shot(box: dict):
    if box.get("samples"):
        s = max(box["samples"], key=lambda s: (s[3] - s[1]) * (s[4] - s[2]))
        return s[0], s[1:5]
    if box.get("x1") is not None:
        return 0.0, [box["x1"], box.get("y1", 0), box.get("x2", 0), box.get("y2", 0)]
    return None


def cut_out(path: Path, is_video: bool, seconds: float, box):
    import cv2

    if is_video:
        capture = cv2.VideoCapture(str(path))
        try:
            capture.set(cv2.CAP_PROP_POS_MSEC, seconds * 1000)
            ok, frame = capture.read()
        finally:
            capture.release()
        if not ok:
            return None
    else:
        frame = cv2.imread(str(path))
        if frame is None:
            return None
    x1, y1, x2, y2 = (int(max(0, v)) for v in box)
    crop = frame[y1:y2, x1:x2]
    if crop.shape[0] < 24 or crop.shape[1] < 12:
        return None
    scale = MAX_SIDE / max(crop.shape[:2])
    resized = cv2.resize(crop, None, fx=scale, fy=scale) if scale < 1 else crop
    return resized, int(crop.shape[0])  # the picture, and how tall the person really was in the frame


class Command(BaseCommand):
    help = "Write data/people/labels.json and data/people/crops/*.jpg from the people you described."

    def add_arguments(self, parser):
        parser.add_argument("--out", default=str(evidence_root().parent / "people"))

    def handle(self, *args, out, **options):
        import cv2

        out = Path(out)
        (out / "crops").mkdir(parents=True, exist_ok=True)
        for old in (out / "crops").glob("*.jpg"):
            old.unlink()
        from peoplelabel.models import PersonLabel

        rows, skipped = [], 0
        newest = {}
        for case_id in PersonLabel.objects.values_list("case_id", flat=True).distinct():
            newest.update(newest_labels(case_id))
        groups: dict = {}
        for label in newest.values():
            obs, ev = label.observation, label.evidence
            shot = best_shot(obs.box or {}) if obs else None
            if shot is None or ev is None or not ev.file_path:
                skipped += 1
                continue
            cut = cut_out(safe_absolute_path(ev.file_path), ev.kind == "video", shot[0], shot[1])
            if cut is None:
                skipped += 1
                continue
            crop, pixels_high = cut
            name = f"{len(rows):04d}.jpg"
            cv2.imwrite(str(out / "crops" / name), crop)
            rows.append({
                "crop": name, "upper_type": label.upper_type, "lower_type": label.lower_type,
                "carried": label.carried, "headwear": label.headwear, "sentence": label.sentence,
                "pixels_high": pixels_high,
                "source": groups.setdefault(str(ev.id), len(groups)),  # 0, 1, 2... never the real id
            })
        (out / "labels.json").write_text(json.dumps({"rows": rows}, indent=1))
        self.stdout.write(f"Wrote {len(rows)} people to {out}  (left out {skipped})")
        self.stdout.write(f"{sum(1 for r in rows if r['sentence'])} of them have a sentence.")
