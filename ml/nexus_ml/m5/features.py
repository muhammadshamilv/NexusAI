"""Comparison values for the evidence ranker (M5), brief section C8.

For one QUERY observation and one CANDIDATE observation (from different evidence)
we work out the values in the C8 table. An unknown value is NaN ("empty"):
an unknown colour is NOT a wrong colour. LightGBM understands NaN natively.
"""
import json
import math

import numpy as np

MATCH_FEATURES = ["upper_match", "lower_match", "carried_match", "headwear_match",
                  "vehicle_colour_match"]
FEATURES = ["visual_similarity", "text_similarity", "class_match"] + MATCH_FEATURES + [
    "attributes_compared", "time_closeness", "place_closeness", "direction_match",
    "detection_confidence", "crop_height", "track_seconds", "witness_uncertain"]

# groups used for the ablation table in the report
GROUPS = {
    "visual": ["visual_similarity", "text_similarity"],
    "attributes": ["class_match"] + MATCH_FEATURES + ["attributes_compared", "direction_match"],
    "time": ["time_closeness"],
    "place": ["place_closeness"],
    "quality": ["detection_confidence", "crop_height", "track_seconds", "witness_uncertain"],
}

# A better value may never LOWER the score (brief C8, step 3). 0 = no rule.
MONOTONE = {f: (1 if f in ["visual_similarity", "text_similarity", "class_match"] + MATCH_FEATURES
                + ["time_closeness", "place_closeness", "direction_match"] else 0) for f in FEATURES}

NAN = float("nan")


def _agree(a, b):
    """1.0 same, 0.0 different, NaN if either is unknown."""
    if a is None or b is None:
        return NAN
    return 1.0 if a == b else 0.0


def _mean_known(values):
    vals = [v for v in values if not math.isnan(v)]
    return sum(vals) / len(vals) if vals else NAN


def _group_match(qa, ca, slot):
    if slot in ("upper", "lower"):
        return _mean_known([_agree(qa[slot + "_colour"], ca[slot + "_colour"]),
                            _agree(qa[slot + "_type"], ca[slot + "_type"])])
    # carried / headwear: compare the kind first; compare colour only if both really have one
    kind = _agree(qa[slot], ca[slot])
    if math.isnan(kind):
        return NAN
    if qa[slot] != "none" and ca[slot] != "none":
        return _mean_known([kind, _agree(qa[slot + "_colour"], ca[slot + "_colour"])])
    return kind


def _cos(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def pair_features(q, c):
    qa, ca = q["attrs"], c["attrs"]
    same_class = q["cls"] == c["cls"]
    has_emb = q.get("emb") is not None and c.get("emb") is not None   # hand-written cases have no pictures
    f = {"visual_similarity": _cos(q["emb"], c["emb"]) if has_emb else NAN,
         "text_similarity": (_cos(q["emb_text"], c["emb_text"])
                             if q["kind"] == "statement" and c["kind"] == "statement"
                             and q.get("emb_text") is not None and c.get("emb_text") is not None else NAN),
         "class_match": 1.0 if same_class else 0.0}
    if same_class and q["cls"] == "person":
        for slot in ("upper", "lower", "carried", "headwear"):
            f[slot + "_match"] = _group_match(qa, ca, slot)
        f["vehicle_colour_match"] = NAN
    elif same_class:                                   # two vehicles of the same type
        for m in MATCH_FEATURES:
            f[m] = NAN
        f["vehicle_colour_match"] = _agree(qa["vehicle_colour"], ca["vehicle_colour"])
    else:
        for m in MATCH_FEATURES:
            f[m] = NAN
    f["attributes_compared"] = float(sum(not math.isnan(f[m]) for m in MATCH_FEATURES))
    # time: 1 if the ranges overlap, else exp(-minutes apart / 15)
    gap = max(q["t_start"] - c["t_end"], c["t_start"] - q["t_end"], 0.0)
    f["time_closeness"] = 1.0 if gap == 0 else math.exp(-gap / 15)
    metres = math.hypot(q["x"] - c["x"], q["y"] - c["y"])
    f["place_closeness"] = math.exp(-metres / 300)
    f["direction_match"] = _agree(q["direction"], c["direction"])
    f["detection_confidence"] = NAN if c["det_conf"] is None else c["det_conf"]
    f["crop_height"] = NAN if c["crop_h"] is None else c["crop_h"]
    f["track_seconds"] = NAN if c["track_s"] is None else c["track_s"]
    unc = [o["uncertain"] for o in (q, c) if o["uncertain"] is not None]
    f["witness_uncertain"] = float(max(unc)) if unc else NAN
    return f


def label_of(q, c):
    """2 = same person or same vehicle, 1 = person and THEIR vehicle, 0 = unrelated."""
    if q["identity"] == c["identity"]:
        return 2
    if q["owner"] == c["owner"]:
        return 1
    return 0


def candidates_for(case, q, max_n=50):
    """Observations from DIFFERENT evidence. Keep the 50 closest by embedding."""
    cands = [o for o in case["observations"] if o["evidence"] != q["evidence"]]
    if len(cands) > max_n and q.get("emb") is not None:
        cands.sort(key=lambda o: -_cos(q["emb"], o["emb"]))
        cands = cands[:max_n]
    return cands


def build_rows(cases):
    """One row per (query, candidate). A query with no true link is skipped
    (a ranking with nothing to find cannot be scored)."""
    rows = []
    for case in cases:
        for q in case["observations"]:
            cands = candidates_for(case, q)
            labels = [label_of(q, c) for c in cands]
            if max(labels, default=0) < 2:
                continue
            qid = f'{case["case_id"]}:{q["id"]}'
            for c, y in zip(cands, labels):
                row = {"case_id": case["case_id"], "family_id": case["family_id"],
                       "split": case["split"], "qid": qid, "cid": c["id"], "label": y}
                row.update(pair_features(q, c))
                rows.append(row)
    return rows


def load_cases(path):
    return [json.loads(line) for line in open(path)]


# ---------------- baseline: hand-set weights (brief C8, step 1) ----------------
def baseline_score(row):
    """0.30 visual + 0.30 attributes + 0.20 time + 0.15 place + 0.05 quality.
    Empty values are left out and we divide by the weights that remain."""
    parts = []
    parts.append((0.30, (row["visual_similarity"] + 1) / 2))
    attrs = [row[m] for m in MATCH_FEATURES if not math.isnan(row[m])]
    parts.append((0.30, sum(attrs) / len(attrs) if attrs else NAN))
    parts.append((0.20, row["time_closeness"]))
    parts.append((0.15, row["place_closeness"]))
    qual = []
    if not math.isnan(row["detection_confidence"]):
        qual.append(row["detection_confidence"])
    if not math.isnan(row["crop_height"]):
        qual.append(min(row["crop_height"] / 150, 1.0))
    if not math.isnan(row["track_seconds"]):
        qual.append(min(row["track_seconds"] / 10, 1.0))
    parts.append((0.05, sum(qual) / len(qual) if qual else NAN))
    use = [(w, v) for w, v in parts if not math.isnan(v)]
    return sum(w * v for w, v in use) / sum(w for w, _ in use)
