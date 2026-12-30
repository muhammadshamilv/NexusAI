"""Fine-tune a YOLO detector on our frames + a COCO subset (run in Colab).

Our own train frames are repeated --repeat times so the 3,000 COCO photos do
not drown them. Validation uses only OUR val frames. The test frames are never
given to this script.

Usage (Colab):
  python train_detector.py --weights yolo26s.pt --ours /content/ours \
      --coco /content/coco9 --out /content/drive/MyDrive/nexus_runs --name m1_yolo26s
"""
import argparse
import glob
import os

CLASSES = ["person", "backpack", "handbag", "suitcase", "bicycle",
           "car", "motorcycle", "bus", "truck"]


def write_data_files(ours, coco, work, repeat):
    ours_imgs = sorted(glob.glob(os.path.join(ours, "images", "train", "*.jpg")))
    coco_imgs = sorted(glob.glob(os.path.join(coco, "images", "train", "*.jpg"))) if coco else []
    assert ours_imgs, "no frames found in " + ours
    assert not any("/test/" in p for p in ours_imgs), "test frames must never be used for training"
    os.makedirs(work, exist_ok=True)
    train_txt = os.path.join(work, "train.txt")
    with open(train_txt, "w") as f:
        for p in ours_imgs * repeat + coco_imgs:
            f.write(os.path.abspath(p) + "\n")
    yaml_path = os.path.join(work, "data.yaml")
    with open(yaml_path, "w") as f:
        f.write(f"train: {train_txt}\n")
        f.write(f"val: {os.path.abspath(os.path.join(ours, 'images', 'val'))}\n")
        f.write("names:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(CLASSES)))
    print(f"train list: {len(ours_imgs)} ours x{repeat} + {len(coco_imgs)} COCO = "
          f"{len(ours_imgs) * repeat + len(coco_imgs)} images")
    return yaml_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--ours", required=True)
    ap.add_argument("--coco", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--repeat", type=int, default=8)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--patience", type=int, default=10)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--freeze", type=int, default=10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()

    from ultralytics import YOLO

    last = os.path.join(a.out, a.name, "weights", "last.pt")
    if a.resume and os.path.exists(last):
        YOLO(last).train(resume=True)
        return
    data = write_data_files(a.ours, a.coco, os.path.join("/content", "work_" + a.name), a.repeat)
    model = YOLO(a.weights)
    model.train(data=data, epochs=a.epochs, patience=a.patience, imgsz=a.imgsz,
                batch=a.batch, freeze=a.freeze, seed=a.seed, device=0, workers=2,
                project=a.out, name=a.name, exist_ok=True,
                flipud=0.0, fliplr=0.5, degrees=0.0, hsv_v=0.4, mosaic=1.0,
                close_mosaic=5, plots=True)
    best = YOLO(os.path.join(a.out, a.name, "weights", "best.pt"))
    r = best.val(data=data, imgsz=a.imgsz, batch=a.batch, conf=0.001, device=0, plots=False)
    print(f"\nVAL  mAP50-95 = {r.box.map:.3f}   mAP50 = {r.box.map50:.3f}")


if __name__ == "__main__":
    main()
