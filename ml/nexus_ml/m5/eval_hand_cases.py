"""Test the evidence ranker (M5) on cases written BY HAND (brief C3.3 and C8).

The hand-written cases have no pictures, so visual_similarity and text_similarity
are EMPTY for them. This is a harder and more honest test than the synthetic one.
Nothing here is used for training or for tuning.

Usage:
  python eval_hand_cases.py --hand hand_cases.csv --cases cases.jsonl --model m5_ranker.txt
Write your cases in the CSV (see hand_cases_template.csv). Cases whose name starts
with EXAMPLE are skipped in the scores.
"""
import argparse
import csv
import math
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd

import features as F
import train_ranker as T

warnings.filterwarnings("ignore")
ATTRS = ["upper_colour", "upper_type", "lower_colour", "lower_type", "carried", "carried_colour",
         "headwear", "headwear_colour", "vehicle_colour"]


def minutes(s):
    h, m = s.strip().split(":")
    return int(h) * 60 + int(m)


def blank(v):
    v = (v or "").strip()
    return None if v == "" else v


def read_cases(path):
    cases = {}
    for n, r in enumerate(csv.DictReader(open(path, newline="")), start=2):
        if not blank(r["case"]):
            continue
        try:
            ev, who, cls = r["evidence"].strip(), r["who"].strip(), r["class"].strip()
            start = minutes(r["start"])
            end = minutes(r["end"]) if blank(r["end"]) else start
            kind = "statement" if ev.lower().startswith("stmt") else "camera"
            ident = who if cls == "person" else f"{who}_{cls}"
            attrs = {k: blank(r[k]) for k in ATTRS}
            o = {"id": f"r{n}", "evidence": ev, "kind": kind, "identity": ident, "owner": who,
                 "cls": cls, "attrs": attrs, "t_start": start, "t_end": end,
                 "x": float(r["x"]), "y": float(r["y"]), "direction": blank(r["direction"]),
                 "det_conf": None, "crop_h": None, "track_s": None,
                 "uncertain": (int(r["uncertain"]) if blank(r["uncertain"]) and kind == "statement" else None),
                 "emb": None}
        except Exception as e:                                     # tell the writer which row is wrong
            raise SystemExit(f"Problem in CSV line {n}: {e!r}. Check the times (HH:MM) and the numbers.")
        c = cases.setdefault(r["case"].strip(), {"case_id": r["case"].strip(), "family_id": r["case"].strip(),
                                                 "split": "hand", "observations": []})
        c["observations"].append(o)
    return list(cases.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", required=True)
    ap.add_argument("--cases", required=True, help="the synthetic cases, to train the no-picture model")
    ap.add_argument("--model", required=True)
    a = ap.parse_args()

    hand = [c for c in read_cases(a.hand) if not c["case_id"].upper().startswith("EXAMPLE")]
    rows = F.build_rows(hand)
    if not rows:
        raise SystemExit("No scorable cases yet (the EXAMPLE cases are skipped). Add your own cases.")
    df = pd.DataFrame(rows).reset_index(drop=True)
    print(f"hand-written: {df.case_id.nunique()} cases, {df.qid.nunique()} searches, {len(df)} pairs")

    out = {}
    out["baseline (hand-set weights)"] = T.score_table(df, np.array([F.baseline_score(r) for r in df.to_dict('records')]))
    m = lgb.Booster(model_file=a.model)
    out["trained ranker (pictures empty)"] = T.score_table(df, m.predict(df[F.FEATURES]))

    syn = pd.DataFrame(F.build_rows(F.load_cases(a.cases))).reset_index(drop=True)
    nov = [f for f in F.FEATURES if f not in F.GROUPS["visual"]]
    m2 = T.fit(syn[syn.split == "train"].reset_index(drop=True), syn[syn.split == "val"].reset_index(drop=True), nov)
    out["trained without picture values"] = T.score_table(df, m2.predict(df[nov]))
    print("\nHAND-WRITTEN CASES (never used for training)\n" + pd.DataFrame(out).round(4).to_string())
    print("\nPicture values are empty here, so expect lower numbers than on synthetic cases.")


if __name__ == "__main__":
    main()
