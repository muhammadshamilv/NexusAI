"""Run M1 on a short video, one frame per second, and write a side-by-side video.

  uv run --project ml python ml/nexus_ml/m1/detect_video.py ~/Downloads/clip.mp4

Left side = pretrained yolo26s (the default), right side = our trained model.
Use a SHORT clip (under about 1 minute). It prints what was found per second and saves
ml/data/meva/tests/video_<name>.mp4 (not in Git). Boxes only describe things, never people.
"""
import argparse, os, sys
import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detect_full import detect, draw, BAGS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--left", default="yolo26m.pt")
    ap.add_argument("--right", default="ml/weights/m1_yolo26s_t4b_best.pt")
    ap.add_argument("--every", type=float, default=1.0, help="seconds between frames")
    ap.add_argument("--max-frames", type=int, default=60)
    ap.add_argument("--out", default="ml/data/meva/tests")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    video = os.path.expanduser(a.video)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, int(round(fps * a.every)))
    ml, mr = YOLO(a.left), YOLO(a.right)
    name = os.path.splitext(os.path.basename(video))[0]
    path = os.path.join(a.out, f"video_{name}.mp4")
    frames_dir = os.path.join(a.out, f"frames_{name}")
    writer, rows, i, n = None, [], 0, 0
    print(f"{video}: {total} frames at {fps:.0f} fps; one frame every {a.every:g} s (max {a.max_frames})")
    print("sec   LEFT (pretrained)                 RIGHT (ours)")
    while n < a.max_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, frame = cap.read()
        if not ok:
            break
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        res = []
        for m in (ml, mr):
            dets = detect(m, img)
            res.append(dets)
        def short(d):
            c = {}
            for x in d:
                c[x["cls"]] = c.get(x["cls"], 0) + 1
            return ", ".join(f"{v} {k}" for k, v in sorted(c.items())) or "-"
        print(f"{i / fps:4.0f}  {short(res[0]):32s}  {short(res[1])}")
        rows.append(res)
        tiles = []
        for tag, d in zip(("pretrained", "ours"), res):
            t = img.copy()
            draw(t, d, "/tmp/_t.jpg")
            t = np.array(Image.open("/tmp/_t.jpg"))
            cv2.putText(t, tag, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            tiles.append(cv2.cvtColor(t, cv2.COLOR_RGB2BGR))
        both = np.hstack(tiles)
        os.makedirs(frames_dir, exist_ok=True)
        cv2.imwrite(os.path.join(frames_dir, f"second_{i / fps:03.0f}.jpg"), both)   # always opens
        if writer is None:
            h, w = both.shape[:2]
            for code in ("avc1", "mp4v"):                                         # avc1 plays on a Mac
                writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*code), 2, (w, h))
                if writer.isOpened():
                    break
        writer.write(both)
        i += step
        n += 1
    cap.release()
    if writer:
        writer.release()
    if rows:
        def tot(k, cls):
            return sum(1 for r in rows if any(x["cls"] in cls for x in r[k]))
        print(f"\nframes checked: {len(rows)}")
        for k, tag in ((0, "pretrained"), (1, "ours")):
            print(f"{tag:10s}: frames with a person {tot(k, ['person'])}, with a vehicle "
                  f"{tot(k, ['car', 'truck', 'bus', 'motorcycle', 'bicycle'])}, with a bag {tot(k, BAGS)}")
        print("saved", path)
        print("pictures of every second are in", frames_dir, "(open the folder, press space on a picture, use the arrow keys)")
    else:
        print("could not read any frame from this video")


if __name__ == "__main__":
    main()
