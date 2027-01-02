"""Build a BAG test from COCO pictures that no model of ours trained on (COCO 'val2017').

  python3 ml/nexus_ml/m1/make_coco_bag_test.py            (300 pictures)

Picks val2017 pictures that hold a SMALL backpack, handbag or suitcase (box shorter than 15% of the
picture height, so it looks like a far-away bag on CCTV). Writes them like our own split called
'cocobag', so the normal scoring works:

  uv run --project ml python ml/nexus_ml/m1/baseline_eval.py <weights> cocobag

Saves to ml/data/meva/dataset/{images,labels}/cocobag/ and ml/data/coco_val/ (git-ignored).
COCO: annotations CC BY 4.0, images under their Flickr licences (research use). Never commit them.
These are NOT CCTV pictures. They show whether a model can find small bags at all.
"""
import json
import os
import random
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_coco_subset import CLASSES, to_yolo_lines  # same class order as everywhere else

ANN_URL = "http://images.cocodataset.org/annotations/annotations_trainval2017.zip"
IMG_URL = "http://images.cocodataset.org/val2017/{:012d}.jpg"
CACHE = "ml/data/coco_val"
OUT = "ml/data/meva/dataset"
BAGS = ("backpack", "handbag", "suitcase")


def load_val_annotations():
    path = f"{CACHE}/instances_val2017.json"
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        zpath = f"{CACHE}/annotations_trainval2017.zip"
        if not os.path.exists(zpath):
            print("downloading COCO annotations (~250 MB, one time)...", flush=True)
            urllib.request.urlretrieve(ANN_URL, zpath)
        with zipfile.ZipFile(zpath) as z:
            z.extract("annotations/instances_val2017.json", CACHE)
        os.replace(f"{CACHE}/annotations/instances_val2017.json", path)
    return json.load(open(path))


def choose(data, n, seed, max_rel_height=0.15):
    cat = {c["id"]: CLASSES.index(c["name"]) for c in data["categories"] if c["name"] in CLASSES}
    size = {im["id"]: (im["width"], im["height"]) for im in data["images"]}
    boxes, small = {}, set()
    for a in data["annotations"]:
        if a["category_id"] not in cat or a.get("iscrowd", 0):
            continue
        i = a["image_id"]
        boxes.setdefault(i, []).append((cat[a["category_id"]], a["bbox"]))
        if CLASSES[cat[a["category_id"]]] in BAGS:
            h = size[i][1]
            if 8 <= a["bbox"][3] <= max_rel_height * h:
                small.add(i)
    ids = sorted(small)
    random.Random(seed).shuffle(ids)
    return sorted(ids[:n]), boxes, size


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


def main(n=300, seed=7):
    ids, boxes, size = choose(load_val_annotations(), n, seed)
    img_dir, lab_dir = f"{OUT}/images/cocobag", f"{OUT}/labels/cocobag"
    os.makedirs(img_dir, exist_ok=True)
    os.makedirs(lab_dir, exist_ok=True)
    jobs = [(IMG_URL.format(i), f"{img_dir}/coco_{i:012d}.jpg") for i in ids]
    with ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(fetch, jobs))
    counts = {c: 0 for c in CLASSES}
    kept = 0
    for i, good, (_, dest) in zip(ids, ok, jobs):
        if not good:
            continue
        w, h = size[i]
        lines = to_yolo_lines(boxes[i], w, h)
        open(f"{lab_dir}/{os.path.basename(dest)[:-4]}.txt", "w").write("\n".join(lines) + "\n")
        for ln in lines:
            counts[CLASSES[int(ln.split()[0])]] += 1
        kept += 1
    print(f"pictures ready: {kept} of {len(ids)}")
    print("boxes per class:", counts)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
