"""M6 - find the most similar stored cases for one new case.

  uv run --project ml python ml/nexus_ml/m6/find_similar.py \
      --query ml/data/synthetic/query_abduction.json \
      --cases ml/data/synthetic/cases.jsonl --weights ml/weights/m6_weights.json

The query file is the case fingerprint (clothing, actions, category, vehicle,
time of day, place type). In the real system the server's mapper fills it in
from the statements; here it is typed by hand.
"""
import argparse, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fingerprint import SIM_NAMES, load_fingerprints, similarities

ap = argparse.ArgumentParser()
ap.add_argument("--query", required=True)
ap.add_argument("--cases", required=True)
ap.add_argument("--weights", default="ml/weights/m6_weights.json")
ap.add_argument("--top", type=int, default=5)
a = ap.parse_args()

q = json.load(open(a.query))
q.setdefault("case_id", "QUERY")
w = json.load(open(a.weights))
fps = load_fingerprints(a.cases)
known = {f["category"] for f in fps}
if q["category"] not in known:
    print(f"NOTE: category '{q['category']}' is not in the stored cases {sorted(known)}.")
    print("      The category value will be 0 for every case until it is added to the taxonomy.\n")

rows = []
for g in fps:
    s = similarities(q, g)
    z = w["intercept"] + sum(x * y for x, y in zip(w["weights"], s))
    rows.append((1 / (1 + math.exp(-z)), g, s))
rows.sort(key=lambda r: -r[0])

print(f"Top {a.top} similar stored cases (SAMPLE cases made by our generator)\n")
for rank, (p, g, s) in enumerate(rows[:a.top], 1):
    why = ", ".join(f"{n} {v:.2f}" for n, v in zip(SIM_NAMES, s))
    print(f"{rank}. {g['case_id']}  score {p:.2f}  {g['category']}, {g['vehicle_type']} {g['vehicle_colour']}, "
          f"{g['part_of_day']}, {g['place_type']}, actions {g['actions']}")
    print(f"   why: {why}")
