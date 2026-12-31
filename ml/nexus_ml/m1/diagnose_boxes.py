"""Why is the score low? Compare a model's boxes with our hand labels, per split.

For every labelled box (ground truth) we find the best-overlapping prediction of
the same class and report: how often it is found, how tightly it overlaps, and
whether predicted boxes are systematically bigger/smaller than ours.

Usage: python diagnose_boxes.py <weights> [conf=0.25]
Works with the pretrained COCO models and with our own 9-class models.
"""
import os
import statistics as st
import sys

ROOT = "ml/data/meva/dataset"
TO_COCO = [0, 24, 26, 28, 1, 2, 3, 5, 7]


def iou(a, b):
    """Boxes as (x1, y1, x2, y2)."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def xywhn_to_xyxy(cx, cy, w, h):
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def summarise(records):
    """records: list of (best_iou, w_ratio, h_ratio, gt_height) per ground-truth box."""
    n = len(records)
    if n == 0:
        return "no boxes"
    ious = [r[0] for r in records]
    close = [r for r in records if r[0] >= 0.3]
    small = [r for r in records if r[3] < 0.05]
    out = [f"{n:4d} boxes",
           f"found(IoU>=.5) {100 * sum(i >= .5 for i in ious) / n:3.0f}%",
           f"tight(IoU>=.75) {100 * sum(i >= .75 for i in ious) / n:3.0f}%",
           f"median IoU {st.median(ious):.2f}"]
    if close:
        out.append(f"pred/ours width x{st.median(r[1] for r in close):.2f} height x{st.median(r[2] for r in close):.2f}")
    if small:
        out.append(f"small(<5% tall): {len(small)}, found {100 * sum(r[0] >= .5 for r in small) / len(small):.0f}%")
    return " | ".join(out)


def main(weights, conf=0.25):
    from ultralytics import YOLO
    import torch

    model = YOLO(weights)
    mapping = list(range(9)) if len(model.names) == 9 else TO_COCO
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    for split in ("train", "val", "test"):
        img_dir = f"{ROOT}/images/{split}"
        records = []
        for img in sorted(os.listdir(img_dir)):
            lab = f"{ROOT}/labels/{split}/{img[:-4]}.txt"
            if not img.endswith(".jpg") or not os.path.exists(lab):
                continue
            r = model.predict(f"{img_dir}/{img}", imgsz=960, conf=conf, device=device, verbose=False)[0]
            preds = [(int(c), tuple(b)) for c, b in zip(r.boxes.cls.tolist(), r.boxes.xyxyn.tolist())]
            for line in open(lab):
                p = line.split()
                if len(p) != 5:
                    continue
                cls = mapping[int(p[0])]
                gt = xywhn_to_xyxy(*map(float, p[1:]))
                gw, gh = gt[2] - gt[0], gt[3] - gt[1]
                best, bw, bh = 0.0, 1.0, 1.0
                for pc, pb in preds:
                    if pc != cls:
                        continue
                    v = iou(gt, pb)
                    if v > best:
                        best, bw, bh = v, (pb[2] - pb[0]) / gw, (pb[3] - pb[1]) / gh
                records.append((best, bw, bh, gh))
        print(f"{split:5s} {summarise(records)}")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.25)
