"""Check the real models on your own machine: one sentence through M4, one picture through M1.

  uv run --project server --group worker python ml/nexus_ml/inference/check_models.py
  uv run --project server --group worker python ml/nexus_ml/inference/check_models.py --image ~/Downloads/test1.jpg
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

SENTENCE = "The man wore a blue hoodie and black jeans and carried a black backpack. He was not wearing a helmet."

ap = argparse.ArgumentParser()
ap.add_argument("--text", default=SENTENCE)
ap.add_argument("--image")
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
    for d in result.detections:
        note = "  <- bag found on a person" if d.on_person else ""
        print(f"  {d.object_class:10s} confidence {d.confidence}  box {[int(v) for v in d.box]}{note}")
