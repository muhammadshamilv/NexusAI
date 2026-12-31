"""Run M1 on one or more pictures and save a copy with the boxes drawn.

  uv run --project ml python ml/nexus_ml/m1/detect_image.py ~/Downloads/test1.jpg
  uv run --project ml python ml/nexus_ml/m1/detect_image.py ~/Downloads/test1.jpg --compare

--compare also runs the pretrained yolo26s on the same picture, so you can see the difference.
Output pictures go to ml/data/meva/tests/ (not in Git).
"""
import argparse, os
from ultralytics import YOLO

ap = argparse.ArgumentParser()
ap.add_argument("images", nargs="+")
ap.add_argument("--weights", default="ml/weights/m1_yolo26s_t4b_best.pt")
ap.add_argument("--conf", type=float, default=0.25)
ap.add_argument("--imgsz", type=int, default=1280)
ap.add_argument("--compare", action="store_true")
ap.add_argument("--out", default="ml/data/meva/tests")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

models = [("ours", a.weights)]
if a.compare:
    models.append(("pretrained", "yolo26s.pt"))
for tag, w in models:
    model = YOLO(w)
    for img in a.images:
        img = os.path.expanduser(img)
        r = model.predict(img, conf=a.conf, imgsz=a.imgsz, verbose=False)[0]
        print(f"\n[{tag}] {os.path.basename(img)}: {len(r.boxes)} detections")
        for b in r.boxes:
            x1, y1, x2, y2 = [int(v) for v in b.xyxy[0].tolist()]
            print(f"   {r.names[int(b.cls)]:10s} conf {float(b.conf):.2f}  box ({x1},{y1})-({x2},{y2})")
        stem, ext = os.path.splitext(os.path.basename(img))
        out = os.path.join(a.out, f"{tag}_{a.imgsz}_c{int(a.conf*100)}_{stem}{ext}")
        r.save(filename=out)
        print("   saved", out)
