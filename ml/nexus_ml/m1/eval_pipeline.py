"""Fair check: how many of YOUR hand-labelled boxes does each model find, and how many false boxes?

  uv run --project ml python ml/nexus_ml/m1/eval_pipeline.py val

Uses only the labelled frames of the split you name (use 'val'; do not use 'test' for choices).
For each model it runs two ways: PLAIN (one size, no cleanup) and PIPELINE (three sizes,
duplicate cleanup, closer look at each person for bags). A found box counts when it has
the right class and overlaps your box by at least 50% (IoU 0.5).
"""
import argparse, os, sys
import numpy as np
from PIL import Image
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detect_full import detect, run, iou, NINE, BAGS


def gt_boxes(path, w, h):
    out = []
    for line in open(path):
        p = line.split()
        if len(p) != 5:
            continue
        c, cx, cy, bw, bh = int(p[0]), *[float(v) for v in p[1:]]
        out.append({"cls": NINE[c], "box": [(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h]})
    return out


def match(gts, dets):
    tp = 0
    used = set()
    for d in sorted(dets, key=lambda d: -d["conf"]):
        best, bi = 0.0, -1
        for i, g in enumerate(gts):
            if i in used or g["cls"] != d["cls"]:
                continue
            v = iou(g["box"], d["box"])
            if v > best:
                best, bi = v, i
        if best >= 0.5:
            used.add(bi)
            tp += 1
            d["hit"] = bi
    return used, tp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("split", nargs="?", default="val")
    ap.add_argument("--root", default="ml/data/meva/dataset")
    ap.add_argument("--left", default="yolo26m.pt")
    ap.add_argument("--right", default="ml/weights/m1_yolo26s_t4b_best.pt")
    ap.add_argument("--conf", type=float, default=0.4)
    a = ap.parse_args()
    imgs = sorted(f for f in os.listdir(f"{a.root}/images/{a.split}") if f.endswith(".jpg"))
    frames = [(f, f"{a.root}/labels/{a.split}/{f[:-4]}.txt") for f in imgs]
    frames = [(f, l) for f, l in frames if os.path.exists(l)]
    print(f"{len(frames)} labelled '{a.split}' frames")
    models = [("pretrained", YOLO(a.left)), ("ours", YOLO(a.right))]
    table = {}
    for tag, m in models:
        for mode in ("plain", "pipeline"):
            stat = {c: [0, 0, 0] for c in NINE}                      # tp, fp, fn
            for f, l in frames:
                img = Image.open(f"{a.root}/images/{a.split}/{f}").convert("RGB")
                gts = gt_boxes(l, *img.size)
                dets = run(m, np.array(img), a.conf, 960) if mode == "plain" else detect(m, img, a.conf)
                for c in NINE:
                    g = [x for x in gts if x["cls"] == c]
                    d = [x for x in dets if x["cls"] == c]
                    used, tp = match(g, d)
                    stat[c][0] += tp
                    stat[c][1] += len(d) - tp
                    stat[c][2] += len(g) - len(used)
            table[(tag, mode)] = stat
            print("done", tag, mode, flush=True)
    print(f"\nbox found = right class and overlap >= 50% with your box. conf cut-off {a.conf}")
    print("recall = share of your boxes found;  false = boxes that match nothing you labelled\n")
    head = f"{'class':10s} {'yours':>5s} | " + " | ".join(f"{t[:4]}-{m[:4]:<4s} rec/false" for t, m in table)
    print(head)
    for c in NINE + ["ALL", "BAGS"]:
        row = []
        for k, st in table.items():
            if c == "ALL":
                tp, fp, fn = [sum(st[x][i] for x in NINE) for i in range(3)]
            elif c == "BAGS":
                tp, fp, fn = [sum(st[x][i] for x in BAGS) for i in range(3)]
            else:
                tp, fp, fn = st[c]
            row.append((tp, fp, fn))
        yours = row[0][0] + row[0][2]
        if yours == 0 and all(r[1] == 0 for r in row):
            continue
        cells = [f"{(tp / yours if yours else 0):4.2f} / {fp:<4d}" .ljust(18) for tp, fp, fn in row]
        print(f"{c:10s} {yours:5d} | " + " | ".join(cells))


if __name__ == "__main__":
    main()
