"""Fine-tune a YOLO detector on our frames + a COCO subset (Colab GPU or Mac).

Our own train frames are repeated --repeat times so the 3,000 COCO photos do
not drown them. Validation uses only OUR val frames. The test frames are never
given to this script.

Usage (Colab):
  python train_detector.py --weights yolo26s.pt --ours /content/ours \
      --coco /content/coco9 --out /content/drive/MyDrive/nexus_runs --name m1_yolo26s
Usage (Mac, Apple chip):
  add  --device mps --work ml/data/meva/_work  and point --ours / --coco / --out
  at folders on the Mac. --fraction 0.05 makes a quick speed test.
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
    ap.add_argument("--device", default="0", help='"0" = Colab GPU, "mps" = Mac')
    ap.add_argument("--work", default="", help="folder for train.txt and data.yaml")
    ap.add_argument("--fraction", type=float, default=1.0, help="use only this share of the train list (speed test)")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)

    from ultralytics import YOLO

    last = os.path.join(a.out, a.name, "weights", "last.pt")
    if a.resume and os.path.exists(last):
        YOLO(last).train(resume=True)
        return
    work = a.work or os.path.join("/content", "work_" + a.name)
    data = write_data_files(a.ours, a.coco, os.path.abspath(work), a.repeat)
    model = YOLO(a.weights)
    model.train(data=data, epochs=a.epochs, patience=a.patience, imgsz=a.imgsz,
                batch=a.batch, freeze=a.freeze, seed=a.seed, device=a.device, workers=a.workers, fraction=a.fraction,
                project=a.out, name=a.name, exist_ok=True,
                flipud=0.0, fliplr=0.5, degrees=0.0, hsv_v=0.4, mosaic=1.0,
                close_mosaic=5, plots=True)
    # the fixed schedule runs to the end; we judge the LAST model, not "best"
    last_model = YOLO(os.path.join(a.out, a.name, "weights", "last.pt"))
    r = last_model.val(data=data, imgsz=a.imgsz, batch=a.batch, conf=0.001, device=a.device, plots=False)
    print(f"\nVAL (last.pt)  mAP50-95 = {r.box.map:.3f}   mAP50 = {r.box.map50:.3f}")


if __name__ == "__main__":
    main()
