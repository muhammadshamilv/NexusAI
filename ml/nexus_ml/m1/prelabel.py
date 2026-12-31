"""Run the pretrained detector over every frame and record what it sees.

Reads  ml/data/meva/frames/<split>/<camera>/*.jpg
Writes ml/data/meva/prelabels/<split>/<camera>/<frame>.txt   (YOLO format boxes)
       ml/data/meva/detections_summary.csv   (counts per frame, per class)

IMPORTANT: for the TEST split we only count; we do NOT write box files,
because the brief says the test set must be labelled without seeing
model suggestions.

Usage: python prelabel.py [weights, default yolo26s.pt]
"""
import csv
import glob
import os
import sys

ROOT = "ml/data/meva"
WEIGHTS = sys.argv[1] if len(sys.argv) > 1 else "yolo26s.pt"
CONF = 0.25
IMGSZ = 960

# our 9 classes, in a fixed order
CLASSES = ["person", "backpack", "handbag", "suitcase", "bicycle",
           "car", "motorcycle", "bus", "truck"]
# the pretrained model's names -> our class number
OURS = {name: i for i, name in enumerate(CLASSES)}


def to_yolo_lines(names, cls_ids, xywhn):
    """Turn one image's detections into YOLO text lines; skip classes we don't use."""
    lines, counts = [], [0] * len(CLASSES)
    for c, (cx, cy, w, h) in zip(cls_ids, xywhn):
        ours = OURS.get(names[int(c)])
        if ours is None:
            continue
        counts[ours] += 1
        lines.append(f"{ours} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
    return lines, counts


def main():
    from ultralytics import YOLO
    import torch

    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print("model:", WEIGHTS, "| device:", device)
    model = YOLO(WEIGHTS)

    paths = sorted(glob.glob(os.path.join(ROOT, "frames", "*", "*", "*.jpg")))
    print("frames to scan:", len(paths))
    rows = []
    for n, p in enumerate(paths, 1):
        parts = p.split(os.sep)
        split, cam, name = parts[-3], parts[-2], parts[-1][:-4]
        r = model.predict(p, imgsz=IMGSZ, conf=CONF, device=device, verbose=False)[0]
        lines, counts = to_yolo_lines(r.names, r.boxes.cls.tolist(), r.boxes.xywhn.tolist())
        if split != "test":
            out_dir = os.path.join(ROOT, "prelabels", split, cam)
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, name + ".txt"), "w") as f:
                f.write("\n".join(lines) + ("\n" if lines else ""))
        rows.append([split, cam, name, sum(counts)] + counts)
        if n % 100 == 0:
            print(f"  {n}/{len(paths)}", flush=True)

    with open(os.path.join(ROOT, "detections_summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["split", "camera", "frame", "total"] + CLASSES)
        w.writerows(rows)

    # short report: how many frames per camera have anything in them
    print("\nframes with at least one detection, per camera:")
    seen = {}
    for split, cam, _, total, *_ in rows:
        k = (split, cam)
        a, b = seen.get(k, (0, 0))
        seen[k] = (a + (total > 0), b + 1)
    for (split, cam), (a, b) in sorted(seen.items()):
        print(f"  {split:5s} {cam:14s} {a:3d} of {b}")


if __name__ == "__main__":
    main()
