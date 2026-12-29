"""Make contact sheets: one picture from the middle of every video clip, in a grid.

Why: we must split frames BY CAMERA (frames from one camera must not be in both
training and test). The file names do not say which camera is which, so we look.

Run (from the repo root):
  uv run --project ml python ml/nexus_ml/m1/contact_sheet.py
  uv run --project ml python ml/nexus_ml/m1/contact_sheet.py --overlay    (reads the camera code printed in the corner)

Writes into ml/data/meva/contact/ (git-ignored): sheet1.jpg, sheet2.jpg, ... and clips_info.csv
Nothing is downloaded or changed; the videos are only read.
"""
import argparse
import csv
import os
from collections import Counter

import cv2

THUMB_W, THUMB_H = 300, 170
BAR = 22  # height of the label bar under each picture


def middle_frame(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None, {}
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if n > 1:
        cap.set(cv2.CAP_PROP_POS_FRAMES, n // 2)
    ok, frame = cap.read()
    cap.release()
    info = {"frames": n, "fps": round(fps, 2), "width": w, "height": h,
            "seconds": round(n / fps, 1) if fps else 0}
    return (frame if ok else None), info


def tile(frame, label):
    pic = cv2.resize(frame, (THUMB_W, THUMB_H))
    bar = pic[:BAR, :, :] * 0                      # black strip for the label
    out = cv2.vconcat([pic, bar])
    cv2.putText(out, label[:44], (4, THUMB_H + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return out


OV_W, OV_H = 960, 40   # corner strip (top-left of the video) that holds the camera code and time


def overlay_tile(frame, label):
    h, w = frame.shape[:2]
    strip = frame[0:int(h * 0.045), 0:int(w * 0.62)]          # top-left corner of the original picture
    strip = cv2.resize(strip, (OV_W, OV_H), interpolation=cv2.INTER_CUBIC)
    head = strip[:18, :, :] * 0
    cv2.putText(head, label[:60], (4, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
    return cv2.vconcat([head, strip])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips-dir", default="ml/data/meva/examples")
    ap.add_argument("--out-dir", default="ml/data/meva/contact")
    ap.add_argument("--per-sheet", type=int, default=40)
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--overlay", action="store_true", help="crop only the camera-code corner of each clip")
    a = ap.parse_args()
    if a.overlay:
        a.cols = 2
        a.per_sheet = 40

    os.makedirs(a.out_dir, exist_ok=True)
    clips = sorted(f for f in os.listdir(a.clips_dir) if f.lower().endswith((".mp4", ".avi", ".mov")))
    print(f"{len(clips)} clips found in {a.clips_dir}")
    tiles, rows, bad = [], [], []
    for name in clips:
        frame, info = middle_frame(os.path.join(a.clips_dir, name))
        if frame is None:
            bad.append(name)
            continue
        rows.append({"clip": name, **info})
        tiles.append((overlay_tile if a.overlay else tile)(frame, name.replace(".mp4", "")))
    blank = tiles[0] * 0 if tiles else None
    sheets = 0
    for start in range(0, len(tiles), a.per_sheet):
        chunk = tiles[start:start + a.per_sheet]
        while len(chunk) % a.cols:
            chunk.append(blank)
        grid = cv2.vconcat([cv2.hconcat(chunk[i:i + a.cols]) for i in range(0, len(chunk), a.cols)])
        sheets += 1
        fname = f"camera_codes{sheets}.png" if a.overlay else f"sheet{sheets}.jpg"
        cv2.imwrite(os.path.join(a.out_dir, fname), grid, [] if a.overlay else [cv2.IMWRITE_JPEG_QUALITY, 85])
    with open(os.path.join(a.out_dir, "clips_info.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["clip", "frames", "fps", "width", "height", "seconds"])
        w.writeheader()
        w.writerows(rows)
    print(f"made {sheets} sheet(s) in {a.out_dir}")
    print("video sizes (width x height): ", dict(Counter(f"{r['width']}x{r['height']}" for r in rows)))
    secs = [r["seconds"] for r in rows]
    if secs:
        print(f"clip length in seconds: shortest {min(secs)}, longest {max(secs)}, total {round(sum(secs))}")
    if bad:
        print("COULD NOT READ:", bad)


if __name__ == "__main__":
    main()
