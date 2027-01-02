"""Which people does a detector miss? By size in the picture, and in which frames.

  uv run --project ml python ml/nexus_ml/m1/missed_people.py val
  uv run --project ml python ml/nexus_ml/m1/missed_people.py val --weights yolo26m.pt

Reads only the split you name and prints numbers. Use 'val' (and 'train') to decide what to fix. Do not use
'test' to make choices. A person counts as found when the detector gives a box of class person that overlaps
your box by at least 50%. Size is the height of YOUR box in pixels. Nothing here identifies anyone.
"""
import argparse, os, sys
import numpy as np
from PIL import Image
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detect_full import detect
from eval_pipeline import gt_boxes, match

BUCKETS = [(0, 40, "under 40 px"), (40, 80, "40 to 80 px"), (80, 160, "80 to 160 px"), (160, 10_000, "160 px and more")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", nargs="?", default="val")
    ap.add_argument("--root", default="ml/data/meva/dataset")
    ap.add_argument("--weights", default="yolo26m.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    a = ap.parse_args()
    folder = f"{a.root}/images/{a.split}"
    frames = [f for f in sorted(os.listdir(folder)) if f.endswith(".jpg") and os.path.exists(f"{a.root}/labels/{a.split}/{f[:-4]}.txt")]
    model = YOLO(a.weights)
    found_by = {b[2]: [0, 0] for b in BUCKETS}  # total, found
    per_frame = []
    for f in frames:
        img = Image.open(f"{folder}/{f}").convert("RGB")
        people = [g for g in gt_boxes(f"{a.root}/labels/{a.split}/{f[:-4]}.txt", *img.size) if g["cls"] == "person"]
        dets = [d for d in detect(model, img, a.conf) if d["cls"] == "person"]
        used, _ = match(people, dets)
        missed = 0
        for i, g in enumerate(people):
            height = g["box"][3] - g["box"][1]
            name = next(b[2] for b in BUCKETS if b[0] <= height < b[1])
            found_by[name][0] += 1
            if i in used:
                found_by[name][1] += 1
            else:
                missed += 1
        per_frame.append((missed, len(people), f, img.size))
    print(f"\n{a.weights} on {len(frames)} '{a.split}' frames, confidence {a.conf}\n")
    print(f"{'person height (your box)':26s} {'boxes':>5s} {'found':>5s} {'share':>6s}")
    for _, _, name in BUCKETS:
        total, hit = found_by[name]
        print(f"{name:26s} {total:5d} {hit:5d} {(hit / total if total else 0):6.2f}")
    print("\nframes with the most missed people:")
    for missed, total, f, size in sorted(per_frame, reverse=True)[:8]:
        print(f"  {f}   missed {missed} of {total}   picture {size[0]}x{size[1]}")


if __name__ == "__main__":
    main()
