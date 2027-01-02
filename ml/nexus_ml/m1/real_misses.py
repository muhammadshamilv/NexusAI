"""Split people the detector 'missed' into: box disagrees (found at a looser overlap) vs really missed.

  uv run --project ml python ml/nexus_ml/m1/real_misses.py val

For each person you drew, we look for a detector box of the same kind. Overlap 0.5 is the strict score
we use everywhere. Overlap 0.3 is loose: the detector saw the person, but drew a different-sized box.
"""
import argparse, glob, os, sys
from PIL import Image
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detect_full import detect
from eval_pipeline import gt_boxes, iou


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split")
    ap.add_argument("--root", default="ml/data/meva/dataset")
    ap.add_argument("--weights", default="yolo26m.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    a = ap.parse_args()
    model = YOLO(a.weights)
    total = strict = loose = 0
    really = []
    for lp in sorted(glob.glob(f"{a.root}/labels/{a.split}/*.txt")):
        name = os.path.basename(lp)[:-4]
        img = Image.open(f"{a.root}/images/{a.split}/{name}.jpg").convert("RGB")
        gts = [g for g in gt_boxes(lp, *img.size) if g["cls"] == "person"]
        dets = [d for d in detect(model, img, a.conf) if d["cls"] == "person"]
        for g in gts:
            total += 1
            best = max((iou(g["box"], d["box"]) for d in dets), default=0.0)
            strict += best >= 0.5
            loose += best >= 0.3
            if best < 0.3:
                h = g["box"][3] - g["box"][1]
                really.append((name, round(h)))
    print(f"people you drew: {total}")
    print(f"found at strict overlap 0.5: {strict}  ({strict/total:.0%})")
    print(f"found at loose overlap 0.3:  {loose}  ({loose/total:.0%})")
    print(f"really missed (no box even at 0.3): {total-loose}  ({(total-loose)/total:.0%})")
    print("\nreally missed, with your box height in px:")
    for n, h in really:
        print(f"  {n}  {h} px")


if __name__ == "__main__":
    main()
