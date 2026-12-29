"""Pick which frames the human will label, and lay them out as a YOLO dataset.

Reads  ml/data/meva/detections_summary.csv, frames/, prelabels/
Writes ml/data/meva/dataset/images/<split>/<camera>_<sec>.jpg
       ml/data/meva/dataset/labels/<split>/<camera>_<sec>.txt  (train/val only: model
           suggestions to CORRECT; test gets NO label files - label it from scratch)
       ml/data/meva/selected.csv
Quota per camera: train 13, val 13, test 15.
"""
import csv
import os
import shutil
from collections import defaultdict

ROOT = "ml/data/meva"
QUOTA = {"train": 13, "val": 13, "test": 15}


def spread(items, k):
    """k items evenly spaced through a time-ordered list."""
    if len(items) <= k:
        return list(items)
    return [items[round(i * (len(items) - 1) / (k - 1))] for i in range(k)]


def choose(rows, k):
    rows = sorted(rows, key=lambda r: r["frame"])
    pool = [r for r in rows if int(r["person"]) > 0
            or int(r["backpack"]) + int(r["handbag"]) + int(r["suitcase"]) > 0]
    if len(pool) < k:  # not enough busy frames: top up with evenly spaced others
        rest = [r for r in rows if r not in pool]
        pool += spread(rest, k - len(pool))
        pool.sort(key=lambda r: r["frame"])
    return spread(pool, k)


def main():
    by_cam = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(ROOT, "detections_summary.csv"))):
        by_cam[(r["split"], r["camera"])].append(r)

    out = []
    for (split, cam), rows in sorted(by_cam.items()):
        img_dir = os.path.join(ROOT, "dataset", "images", split)
        lab_dir = os.path.join(ROOT, "dataset", "labels", split)
        os.makedirs(img_dir, exist_ok=True)
        os.makedirs(lab_dir, exist_ok=True)
        for r in choose(rows, QUOTA[split]):
            name = r["frame"]
            shutil.copy(os.path.join(ROOT, "frames", split, cam, name + ".jpg"),
                        os.path.join(img_dir, name + ".jpg"))
            if split != "test":
                shutil.copy(os.path.join(ROOT, "prelabels", split, cam, name + ".txt"),
                            os.path.join(lab_dir, name + ".txt"))
            out.append([split, cam, name])
        print(f"{split:5s} {cam:13s} {sum(1 for o in out if o[1] == cam)} frames")
    with open(os.path.join(ROOT, "selected.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["split", "camera", "frame"])
        w.writerows(out)
    print("total to label:", len(out))
    for s in QUOTA:
        print(" ", s, sum(1 for o in out if o[0] == s))


if __name__ == "__main__":
    main()
