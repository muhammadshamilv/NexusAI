"""Check the real models on your own machine: one sentence through M4, one picture through M1.

  uv run --project server --group worker python ml/nexus_ml/inference/check_models.py
  uv run --project server --group worker python ml/nexus_ml/inference/check_models.py --image ~/Downloads/test1.jpg
  uv run --project server --group worker python ml/nexus_ml/inference/check_models.py --video CLIP.mp4 --conf 0.2 --imgsz 1280
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

SENTENCE = "The man wore a blue hoodie and black jeans and carried a black backpack. He was not wearing a helmet."

ap = argparse.ArgumentParser()
ap.add_argument("--text", default=SENTENCE)
ap.add_argument("--image")
ap.add_argument("--video")
ap.add_argument("--conf", type=float, default=0.4, help="video: how sure to be (lower finds more)")
ap.add_argument("--bag-conf", type=float, default=0.2, help="video: how sure to be about bags")
ap.add_argument("--imgsz", type=int, default=1280, help="video: detection size (bigger finds small people)")
ap.add_argument("--m4", default="ml/weights/m4_model")
ap.add_argument("--m1", default="ml/weights/yolo26m.pt")
a = ap.parse_args()

from nexus_ml.inference.m4 import extract_spans

print("M4 reads:", a.text)
for s in extract_spans(a.text, os.path.expanduser(a.m4)):
    print(f"  {s.tag:9s} {s.text!r:22s} chars {s.start}-{s.end}  confidence {s.confidence}")

if a.image:
    from nexus_ml.inference.m1 import detect_picture

    result = detect_picture(os.path.expanduser(a.image), os.path.expanduser(a.m1))
    print(f"\nM1 looked at the picture ({result.width}x{result.height}):")
    from nexus_ml.inference.colours import read_picture_colours

    found = read_picture_colours(os.path.expanduser(a.image), [(d.object_class, list(d.box)) for d in result.detections])
    for d, colours in zip(result.detections, found):
        note = "  <- bag found on a person" if d.on_person else ""
        shown = ", ".join(f"{k.replace('_', ' ')} {v['value']} ({v['confidence']})" for k, v in colours.items())
        print(f"  {d.object_class:10s} confidence {d.confidence}  box {[int(v) for v in d.box]}{note}  {shown}")

if a.video:
    from nexus_ml.inference.m1_video import read_video

    result = read_video(os.path.expanduser(a.video), os.path.expanduser(a.m1), conf=a.conf, imgsz=a.imgsz, bag_conf=a.bag_conf)
    print(f"\nM1 followed things in the video ({result['width']}x{result['height']}, {result['frames_read']} frames read):")
    for t in result["tracks"]:
        holder = f"  (carried by track {t['holder']})" if t["holder"] is not None else ""
        shown = ", ".join(f"{k.replace('_', ' ')} {v['value']} ({v['confidence']})" for k, v in t.get("colours", {}).items())
        print(f"  track {t['track_id']:>3}  {t['object_class']:10s} {t['start']:6.1f}s to {t['end']:6.1f}s  {t['direction']}{holder}  {shown}")
    print("Colour check:", result.get("colour_report"))
