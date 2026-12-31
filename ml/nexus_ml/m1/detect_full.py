"""M1 detection pipeline: whole frame, duplicate cleanup, then a closer look at each person for bags.

  uv run --project ml python ml/nexus_ml/m1/detect_full.py ~/Downloads/test1.jpg
  uv run --project ml python ml/nexus_ml/m1/detect_full.py ~/Downloads/test1.jpg --weights yolo26s.pt

Steps
 1. Detect on the whole frame at a size close to the picture's own size, confidence 0.4.
 2. Remove duplicates (same class, overlapping boxes: keep the best).
 3. For every person, cut out the person with a margin, enlarge it, and look again for
    backpack / handbag / suitcase with a low confidence. Keep bags that sit on that person.
The picture with boxes is saved in ml/data/meva/tests/. Nothing here identifies anyone.
"""
import argparse, os
import numpy as np
from PIL import Image
from ultralytics import YOLO

NINE = ["person", "backpack", "handbag", "suitcase", "bicycle", "car", "motorcycle", "bus", "truck"]
BAGS = ["backpack", "handbag", "suitcase"]


def iou(a, b):
    ix1, iy1, ix2, iy2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def inside(small, big):
    """share of the small box that lies inside the big box"""
    ix1, iy1, ix2, iy2 = max(small[0], big[0]), max(small[1], big[1]), min(small[2], big[2]), min(small[3], big[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area = (small[2] - small[0]) * (small[3] - small[1])
    return inter / area if area > 0 else 0.0


def dedupe(dets, thr=0.5):
    """keep the best box when two boxes of the same class overlap, or one sits mostly inside another"""
    dets = sorted(dets, key=lambda d: -d["conf"])
    kept = []
    for d in dets:
        dup = False
        for k in kept:
            if k["cls"] != d["cls"]:
                continue
            if iou(k["box"], d["box"]) > thr or inside(d["box"], k["box"]) > 0.85:
                dup = True
                break
        if not dup:
            kept.append(d)
    return kept


def run(model, img, conf, imgsz):
    r = model.predict(img, conf=conf, imgsz=imgsz, verbose=False)[0]
    out = []
    for b in r.boxes:
        name = r.names[int(b.cls)]
        if name in NINE:
            out.append({"cls": name, "conf": float(b.conf), "box": [float(v) for v in b.xyxy[0].tolist()]})
    return out


def size_for(w, h):
    longest = max(w, h)
    return int(min(1280, max(320, round(longest / 32) * 32)))


def detect(model, img, conf=0.4, bag_conf=0.15, margin=0.25, crop_size=640):
    w, h = img.size
    sizes = sorted({size_for(w, h), 640, 960})                 # three sizes; the best box wins
    sizes = [z for z in sizes if z <= 1280]
    dets = []
    for z in sizes:
        dets += run(model, np.array(img), conf, z)
    dets = dedupe(dets)
    found = []
    for p in [d for d in dets if d["cls"] == "person"]:
        x1, y1, x2, y2 = p["box"]
        mx, my = (x2 - x1) * margin, (y2 - y1) * margin
        cx1, cy1, cx2, cy2 = max(0, x1 - mx), max(0, y1 - my), min(w, x2 + mx), min(h, y2 + my)
        crop = img.crop((int(cx1), int(cy1), int(cx2), int(cy2)))
        cw, ch = crop.size
        scale = crop_size / max(cw, ch)
        crop_big = crop.resize((max(32, int(cw * scale)), max(32, int(ch * scale))))
        for d in run(model, np.array(crop_big), bag_conf, crop_size):
            if d["cls"] not in BAGS:
                continue
            bx = [d["box"][0] / scale + cx1, d["box"][1] / scale + cy1,
                  d["box"][2] / scale + cx1, d["box"][3] / scale + cy1]
            if inside(bx, p["box"]) >= 0.5:                      # the bag is on this person
                found.append({"cls": d["cls"], "conf": d["conf"], "box": bx, "on_person": True})
    # bags that the whole-frame pass already found are not added twice
    for f in sorted(found, key=lambda d: -d["conf"]):
        if not any(k["cls"] in BAGS and iou(k["box"], f["box"]) > 0.3 for k in dets):
            dets.append(f)
    return dets


def draw(img, dets, path):
    from PIL import ImageDraw
    im = img.copy()
    dr = ImageDraw.Draw(im)
    colours = {"person": "#1f4fff", "car": "#10a37f", "truck": "#10a37f", "bus": "#10a37f",
               "bicycle": "#00b8d9", "motorcycle": "#00b8d9"}
    for d in dets:
        c = colours.get(d["cls"], "#ff7a00")
        b = d["box"]
        dr.rectangle(b, outline=c, width=3)
        dr.text((b[0] + 3, max(0, b[1] - 12)), f"{d['cls']} {d['conf']:.2f}", fill=c)
    im.save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("images", nargs="+")
    ap.add_argument("--weights", default="yolo26m.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    ap.add_argument("--bag-conf", type=float, default=0.15)
    ap.add_argument("--out", default="ml/data/meva/tests")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    model = YOLO(a.weights)
    for p in a.images:
        p = os.path.expanduser(p)
        img = Image.open(p).convert("RGB")
        dets = detect(model, img, a.conf, a.bag_conf)
        print(f"\n{os.path.basename(p)}: {len(dets)} detections (size {img.size[0]}x{img.size[1]})")
        for d in sorted(dets, key=lambda d: d["box"][0]):
            tag = "  <- bag found on a person" if d.get("on_person") else ""
            print(f"   {d['cls']:10s} conf {d['conf']:.2f}  box ({int(d['box'][0])},{int(d['box'][1])})-({int(d['box'][2])},{int(d['box'][3])}){tag}")
        stem = os.path.splitext(os.path.basename(p))[0]
        out = os.path.join(a.out, f"full_{os.path.basename(a.weights)[:-3]}_{stem}.jpg")
        draw(img, dets, out)
        print("   saved", out)
