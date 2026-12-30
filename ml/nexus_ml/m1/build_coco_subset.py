"""Build a small COCO training set for our nine classes (run in Colab).

Picks images from COCO train2017 that contain our classes, with extra weight on
the rare ones (suitcase, bus, bicycle, motorcycle, backpack, handbag, truck),
downloads them, and writes YOLO labels in OUR class order.

Usage: python build_coco_subset.py <out_dir> [n_images=3000] [seed=42]
Output: <out_dir>/images/train/*.jpg and <out_dir>/labels/train/*.txt
COCO: annotations CC BY 4.0, images under their Flickr licences (research use).
Never commit the output to Git.
"""
import json
import os
import random
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

CLASSES = ["person", "backpack", "handbag", "suitcase", "bicycle",
           "car", "motorcycle", "bus", "truck"]
ANN_URL = "http://images.cocodataset.org/annotations/annotations_trainval2017.zip"
IMG_URL = "http://images.cocodataset.org/train2017/{:012d}.jpg"
# images wanted per class when n_images = 3000 (rarest first)
QUOTA = [("suitcase", 300), ("bus", 200), ("bicycle", 300), ("motorcycle", 300),
         ("backpack", 450), ("handbag", 450), ("truck", 300)]


def load_annotations(out_dir):
    path = os.path.join(out_dir, "instances_train2017.json")
    if not os.path.exists(path):
        zpath = os.path.join(out_dir, "annotations_trainval2017.zip")
        if not os.path.exists(zpath):
            print("downloading annotations (~250 MB)...", flush=True)
            urllib.request.urlretrieve(ANN_URL, zpath)
        with zipfile.ZipFile(zpath) as z:
            z.extract("annotations/instances_train2017.json", out_dir)
        os.replace(os.path.join(out_dir, "annotations", "instances_train2017.json"), path)
    print("reading annotations...", flush=True)
    return json.load(open(path))


def select_images(per_image, by_class, n, seed):
    """Choose n image ids: rare-class quotas first, then fill with person/car images."""
    rng = random.Random(seed)
    scale = n / 3000
    chosen = set()
    for cls, quota in QUOTA:
        quota = int(quota * scale)
        have = sum(1 for i in chosen if cls in per_image[i]["classes"])
        pool = sorted(by_class[cls] - chosen)
        rng.shuffle(pool)
        chosen.update(pool[:max(0, quota - have)])
    fill = sorted((by_class["person"] | by_class["car"]) - chosen)
    rng.shuffle(fill)
    chosen.update(fill[:max(0, n - len(chosen))])
    return sorted(chosen)[:n] if len(chosen) > n else sorted(chosen)


def to_yolo_lines(boxes, w, h):
    lines = []
    for cls_idx, (x, y, bw, bh) in boxes:
        if bw < 2 or bh < 2:
            continue
        x2, y2 = min(x + bw, w), min(y + bh, h)
        x, y = max(x, 0), max(y, 0)
        cx, cy, nw, nh = (x + x2) / 2 / w, (y + y2) / 2 / h, (x2 - x) / w, (y2 - y) / h
        lines.append(f"{cls_idx} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
    return lines


def fetch(args):
    url, dest = args
    if os.path.exists(dest):
        return True
    for _ in range(3):
        try:
            urllib.request.urlretrieve(url, dest)
            return True
        except Exception:
            pass
    return False


def main(out_dir, n=3000, seed=42):
    os.makedirs(out_dir, exist_ok=True)
    data = load_annotations(out_dir)
    cat = {c["id"]: CLASSES.index(c["name"]) for c in data["categories"] if c["name"] in CLASSES}
    size = {im["id"]: (im["width"], im["height"]) for im in data["images"]}
    per_image = {}
    by_class = {c: set() for c in CLASSES}
    for a in data["annotations"]:
        if a["category_id"] not in cat or a.get("iscrowd", 0):
            continue
        d = per_image.setdefault(a["image_id"], {"classes": set(), "boxes": []})
        idx = cat[a["category_id"]]
        d["classes"].add(CLASSES[idx])
        d["boxes"].append((idx, a["bbox"]))
        by_class[CLASSES[idx]].add(a["image_id"])
    del data
    ids = select_images(per_image, by_class, n, seed)
    print("selected images:", len(ids), flush=True)

    img_dir, lab_dir = os.path.join(out_dir, "images", "train"), os.path.join(out_dir, "labels", "train")
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(lab_dir, exist_ok=True)
    jobs = [(IMG_URL.format(i), os.path.join(img_dir, f"coco_{i:012d}.jpg")) for i in ids]
    with ThreadPoolExecutor(16) as ex:
        ok = list(ex.map(fetch, jobs))
    counts = {c: 0 for c in CLASSES}
    kept = 0
    for i, good, (_, dest) in zip(ids, ok, jobs):
        if not good:
            continue
        w, h = size[i]
        lines = to_yolo_lines(per_image[i]["boxes"], w, h)
        with open(os.path.join(lab_dir, os.path.basename(dest)[:-4] + ".txt"), "w") as f:
            f.write("\n".join(lines) + "\n")
        for ln in lines:
            counts[CLASSES[int(ln.split()[0])]] += 1
        kept += 1
    print(f"images ready: {kept} of {len(ids)}")
    print("boxes per class:", counts)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3000,
         int(sys.argv[3]) if len(sys.argv) > 3 else 42)
