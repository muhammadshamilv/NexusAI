"""Draw what a detector found and missed on a few frames, so you can look at them.

  uv run --project ml python ml/nexus_ml/m1/show_misses.py val school.G330_0276 school.G330_0250

Green box = one of YOUR boxes that the detector found. Red = one of your boxes it missed.
Yellow = a box from the detector that matches nothing you drew. Only people are drawn.
The pictures are saved in ml/data/meva/_misses/ (not in Git). Nothing here identifies anyone.
"""
import argparse, os, sys
import numpy as np
from PIL import Image, ImageDraw
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detect_full import detect
from eval_pipeline import gt_boxes, match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split")
    ap.add_argument("frames", nargs="+", help="frame names, with or without .jpg")
    ap.add_argument("--root", default="ml/data/meva/dataset")
    ap.add_argument("--weights", default="yolo26m.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    a = ap.parse_args()
    model = YOLO(a.weights)
    out = "ml/data/meva/_misses"
    os.makedirs(out, exist_ok=True)
    for name in a.frames:
        name = name.removesuffix(".jpg")
        img = Image.open(f"{a.root}/images/{a.split}/{name}.jpg").convert("RGB")
        people = [g for g in gt_boxes(f"{a.root}/labels/{a.split}/{name}.txt", *img.size) if g["cls"] == "person"]
        dets = [d for d in detect(model, img, a.conf) if d["cls"] == "person"]
        used, _ = match(people, dets)
        hit_dets = {d["hit"] for d in dets if "hit" in d}
        draw = ImageDraw.Draw(img)
        for d in dets:
            if "hit" not in d:
                draw.rectangle(d["box"], outline=(255, 215, 0), width=3)
        for i, g in enumerate(people):
            draw.rectangle(g["box"], outline=(0, 230, 0) if i in used else (255, 40, 40), width=4)
        img.thumbnail((1700, 1700))
        path = f"{out}/{name}.jpg"
        img.save(path, quality=90)
        print(f"{name}: your people {len(people)}, found {len(used)}, missed {len(people) - len(used)}, extra yellow boxes {sum(1 for d in dets if 'hit' not in d)}  ->  {path}")
    print("\nOpen the folder with:  open ml/data/meva/_misses")


if __name__ == "__main__":
    main()
