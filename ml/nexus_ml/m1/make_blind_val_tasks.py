"""Prepare a BLIND relabelling of the validation frames.

Writes ml/data/meva/labelstudio/tasks_val_blind.json: the same 39 val frames,
with NO suggested boxes. Also keeps the old model-style val labels as
ml/data/meva/dataset/labels/val_modelstyle/ so nothing is lost.
"""
import glob
import json
import os
import shutil

import cv2

ROOT = "ml/data/meva"


def main():
    old = f"{ROOT}/dataset/labels/val"
    backup = f"{ROOT}/dataset/labels/val_modelstyle"
    if os.path.isdir(old) and not os.path.isdir(backup):
        shutil.copytree(old, backup)
        print("backed up old val labels to", backup)
    tasks = []
    for img in sorted(glob.glob(f"{ROOT}/dataset/images/val/*.jpg")):
        name = os.path.basename(img)[:-4]
        tasks.append({"data": {"image": f"/data/local-files/?d=dataset/images/val/{name}.jpg",
                               "split": "val_blind", "frame": name}})
    out = f"{ROOT}/labelstudio/tasks_val_blind.json"
    json.dump(tasks, open(out, "w"))
    print(len(tasks), "blind val tasks ->", out)


if __name__ == "__main__":
    main()
