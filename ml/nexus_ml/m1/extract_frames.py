"""Cut one frame every 2 seconds from each raw 5-minute video.

Reads  ml/data/meva/raw/<split>/<file>.avi
Writes ml/data/meva/frames/<split>/<camera>/<camera>_<second>.jpg
       ml/data/meva/frames_index.csv  (split, camera, second, path)
The split (train/val/test) comes from the folder, so a camera never
ends up in two sets.
"""
import csv
import glob
import os
import sys

import cv2

ROOT = sys.argv[1] if len(sys.argv) > 1 else "ml/data/meva"
STEP_SECONDS = 2


def camera_name(path):
    # ...2018-03-11.13-50-01.13-55-01.bus.G505.r13.avi -> bus.G505
    parts = os.path.basename(path).split(".")
    return parts[-4] + "." + parts[-3]


def main():
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "raw", "*", "*.avi"))):
        split = path.split(os.sep)[-2]
        cam = camera_name(path)
        out_dir = os.path.join(ROOT, "frames", split, cam)
        os.makedirs(out_dir, exist_ok=True)
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        every = max(1, round(fps * STEP_SECONDS))
        i = saved = 0
        while True:
            if not cap.grab():          # read the next frame without decoding it
                break
            if i % every == 0:
                ok, frame = cap.retrieve()
                if ok:
                    sec = int(round(i / fps))
                    out = os.path.join(out_dir, f"{cam}_{sec:04d}.jpg")
                    cv2.imwrite(out, frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
                    rows.append([split, cam, sec, out])
                    saved += 1
            i += 1
        cap.release()
        print(f"{split:5s} {cam:14s} {saved} frames")
    with open(os.path.join(ROOT, "frames_index.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["split", "camera", "second", "path"])
        w.writerows(rows)
    print("total frames:", len(rows))


if __name__ == "__main__":
    main()
