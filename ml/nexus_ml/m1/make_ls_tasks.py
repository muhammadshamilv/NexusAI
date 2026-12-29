"""Build the files Label Studio needs from our selected frames.

Reads  ml/data/meva/dataset/images/<split>/*.jpg and labels/<split>/*.txt
Writes ml/data/meva/labelstudio/tasks_<split>.json   (one task per frame)
       ml/data/meva/labelstudio/label_config.xml     (paste into the project)
Train/val tasks carry the model's suggested boxes (to correct).
Test tasks carry NO boxes (label from scratch, blind).
"""
import glob
import json
import os

import cv2

ROOT = "ml/data/meva"
CLASSES = ["person", "backpack", "handbag", "suitcase", "bicycle",
           "car", "motorcycle", "bus", "truck"]


def suggested_boxes(txt_path, w, h):
    result = []
    if not os.path.exists(txt_path):
        return result
    for line in open(txt_path):
        p = line.split()
        if len(p) != 5:
            continue
        c, cx, cy, bw, bh = int(p[0]), *map(float, p[1:])
        result.append({
            "from_name": "label", "to_name": "image", "type": "rectanglelabels",
            "original_width": w, "original_height": h, "image_rotation": 0,
            "value": {"x": (cx - bw / 2) * 100, "y": (cy - bh / 2) * 100,
                      "width": bw * 100, "height": bh * 100, "rotation": 0,
                      "rectanglelabels": [CLASSES[c]]},
        })
    return result


def main():
    out_dir = os.path.join(ROOT, "labelstudio")
    os.makedirs(out_dir, exist_ok=True)
    for split in ("train", "val", "test"):
        tasks = []
        for img in sorted(glob.glob(os.path.join(ROOT, "dataset", "images", split, "*.jpg"))):
            name = os.path.basename(img)[:-4]
            h, w = cv2.imread(img).shape[:2]
            task = {"data": {"image": f"/data/local-files/?d=dataset/images/{split}/{name}.jpg",
                             "split": split, "frame": name}}
            if split != "test":
                boxes = suggested_boxes(os.path.join(ROOT, "dataset", "labels", split, name + ".txt"), w, h)
                task["predictions"] = [{"model_version": "yolo26s-pretrained", "result": boxes}]
            tasks.append(task)
        with open(os.path.join(out_dir, f"tasks_{split}.json"), "w") as f:
            json.dump(tasks, f)
        print(split, len(tasks), "tasks")
    cfg = ['<View>', '  <Image name="image" value="$image" zoom="true"/>',
           '  <RectangleLabels name="label" toName="image">']
    cfg += [f'    <Label value="{c}"/>' for c in CLASSES]
    cfg += ['  </RectangleLabels>', '</View>']
    open(os.path.join(out_dir, "label_config.xml"), "w").write("\n".join(cfg) + "\n")
    print("wrote", out_dir)


if __name__ == "__main__":
    main()
