"""Score a detector on the human-labelled frames of one split.

The pretrained model speaks COCO (80 classes); our labels use our 9 classes.
We build a temporary copy of the split with labels translated to COCO numbers,
run Ultralytics' validator, and print mAP plus per-class numbers.

Usage: python baseline_eval.py <weights> <split>      e.g. yolo26s.pt val
"""
import json
import os
import shutil
import sys

ROOT = "ml/data/meva/dataset"
# our class number -> COCO class number
# person, backpack, handbag, suitcase, bicycle, car, motorcycle, bus, truck
TO_COCO = [0, 24, 26, 28, 1, 2, 3, 5, 7]
OURS = ["person", "backpack", "handbag", "suitcase", "bicycle",
        "car", "motorcycle", "bus", "truck"]


def build_coco_copy(split, mapping=TO_COCO):
    tmp = f"ml/data/meva/_eval_{split}"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(f"{tmp}/images/{split}")
    os.makedirs(f"{tmp}/labels/{split}")
    n = 0
    for img in sorted(os.listdir(f"{ROOT}/images/{split}")):
        if not img.endswith(".jpg"):
            continue
        name = img[:-4]
        lab = f"{ROOT}/labels/{split}/{name}.txt"
        if not os.path.exists(lab):
            continue  # not labelled yet: leave out
        os.symlink(os.path.abspath(f"{ROOT}/images/{split}/{img}"), f"{tmp}/images/{split}/{img}")
        with open(f"{tmp}/labels/{split}/{name}.txt", "w") as out:
            for line in open(lab):
                p = line.split()
                if len(p) == 5:
                    out.write(" ".join([str(mapping[int(p[0])])] + p[1:]) + "\n")
        n += 1
    return tmp, n


def main(weights, split):
    from ultralytics import YOLO
    import torch

    coco_names = YOLO(weights).names
    # a model trained by us already speaks our 9 classes: no translation needed
    mapping = list(range(9)) if len(coco_names) == 9 else TO_COCO
    tmp, n = build_coco_copy(split, mapping)
    print(f"scoring {weights} on {n} labelled '{split}' frames")
    yaml = f"{tmp}/data.yaml"
    with open(yaml, "w") as f:
        f.write(f"path: {os.path.abspath(tmp)}\ntrain: images/{split}\nval: images/{split}\ntest: images/{split}\nnames:\n")
        for i, name in coco_names.items():
            f.write(f"  {i}: {name}\n")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    res = YOLO(weights).val(data=yaml, split=split if split in ("val", "test") else "val", imgsz=960, batch=8, conf=0.001,
                            device=device, plots=False, verbose=False)
    out = {"weights": weights, "split": split, "frames": n,
           "mAP50-95": float(res.box.map), "mAP50": float(res.box.map50), "per_class": {}}
    print(f"\nmAP50-95 = {res.box.map:.3f}   mAP50 = {res.box.map50:.3f}")
    print("class        precision  recall  mAP50  mAP50-95")
    for i, c in enumerate(res.box.ap_class_index):
        p, r, m50, m = res.box.class_result(i)
        name = coco_names[int(c)]
        out["per_class"][name] = [float(p), float(r), float(m50), float(m)]
        print(f"{name:12s} {p:9.3f} {r:7.3f} {m50:6.3f} {m:8.3f}")
    path = f"ml/data/meva/result_{os.path.basename(weights)}_{split}.json"
    json.dump(out, open(path, "w"), indent=1)
    print("saved", path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
