"""Put the labels exported from Label Studio (YOLO zip) into our dataset folder.

Label Studio numbers classes alphabetically; our order is fixed in CLASSES.
This script reads the zip's own classes.txt and translates every class number.

Usage: python import_labels.py <label-studio-export.zip>
Writes ml/data/meva/dataset/labels/<split>/<frame>.txt (replaces the model's
suggestions for those frames with the human-corrected labels).
"""
import collections
import os
import sys
import zipfile

ROOT = "ml/data/meva/dataset"
CLASSES = ["person", "backpack", "handbag", "suitcase", "bicycle",
           "car", "motorcycle", "bus", "truck"]


def main(zip_path):
    z = zipfile.ZipFile(zip_path)
    ls_names = z.read("classes.txt").decode().split()
    remap = {i: CLASSES.index(n) for i, n in enumerate(ls_names)}  # KeyError/ValueError = unknown class
    counts = collections.Counter()
    done = collections.Counter()
    for member in z.namelist():
        if not (member.startswith("labels/") and member.endswith(".txt")):
            continue
        frame = os.path.basename(member)[:-4]
        split = next((s for s in ("train", "val", "test", "fresh")
                      if os.path.exists(f"{ROOT}/images/{s}/{frame}.jpg")), None)
        if split is None:
            print("WARNING: no image for", frame)
            continue
        out = []
        for line in z.read(member).decode().splitlines():
            p = line.split()
            if len(p) != 5:
                continue
            new = remap[int(p[0])]
            counts[CLASSES[new]] += 1
            out.append(" ".join([str(new)] + p[1:]))
        os.makedirs(f"{ROOT}/labels/{split}", exist_ok=True)
        with open(f"{ROOT}/labels/{split}/{frame}.txt", "w") as f:
            f.write("\n".join(out) + ("\n" if out else ""))
        done[split] += 1
    print("frames written:", dict(done))
    print("boxes per class:", {c: counts[c] for c in CLASSES})


if __name__ == "__main__":
    main(sys.argv[1])
