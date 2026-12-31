"""Train and test the evidence ranker M5 (LightGBM lambdarank), brief section C8.

Steps (all on the CPU, takes about a minute):
  1. build one row per (query, candidate) from the synthetic cases
  2. score the hand-set-weights BASELINE on the test cases
  3. train LightGBM (lambdarank, monotone rules, <=31 leaves, <=300 trees, early stopping)
  4. report NDCG@10, MRR, Precision@5 for baseline and model, and an ABLATION table
  5. find the score limit above which at least 90% of links are correct ("Strong")

Usage:
  python train_ranker.py --cases ml/data/synthetic/cases.jsonl --model-out ml/weights/m5_ranker.txt \
         --results-out ml/data/synthetic/m5_results.json
"""
import argparse
import json
import math
import os
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd

import features as F

warnings.filterwarnings("ignore")
from ranx import Qrels, Run, evaluate  # noqa: E402

METRICS = ["ndcg@10", "mrr-l2", "precision@5-l2"]      # -l2: only label 2 counts as correct


def score_table(df, scores):
    qrels = {q: {c: int(y) for c, y in zip(g.cid, g.label) if y > 0} for q, g in df.groupby("qid")}
    run = {q: dict(zip(g.cid, map(float, s))) for (q, g), s in
           zip(df.groupby("qid"), [scores[g.index] for _, g in df.groupby("qid")])}
    res = evaluate(Qrels.from_dict(qrels), Run.from_dict(run), METRICS)
    return {k: round(float(v), 4) for k, v in res.items()}


def fit(train, val, feats, seed=42):
    def ds(d):
        d = d.sort_values("qid", kind="stable")
        return d, lgb.Dataset(d[feats], label=d.label, group=d.groupby("qid", sort=False).size().values,
                              free_raw_data=False)
    train, dtr = ds(train)
    val, dva = ds(val)
    params = dict(objective="lambdarank", metric="ndcg", eval_at=[10], num_leaves=15,
                  learning_rate=0.05, min_data_in_leaf=30, feature_fraction=0.9, seed=seed,
                  monotone_constraints=[F.MONOTONE[f] for f in feats],
                  monotone_constraints_method="advanced", verbosity=-1, deterministic=True,
                  force_row_wise=True)
    return lgb.train(params, dtr, num_boost_round=300, valid_sets=[dva],
                     callbacks=[lgb.early_stopping(30, verbose=False)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--model-out", default="m5_ranker.txt")
    ap.add_argument("--results-out", default="m5_results.json")
    a = ap.parse_args()

    df = pd.DataFrame(F.build_rows(F.load_cases(a.cases))).reset_index(drop=True)
    parts = {s: df[df.split == s].reset_index(drop=True) for s in ("train", "val", "test")}
    for s, d in parts.items():
        print(f"{s:5s}: {d.qid.nunique()} queries, {len(d)} pairs, {d.case_id.nunique()} cases")

    res = {}
    for s in ("val", "test"):
        base = np.array([F.baseline_score(r) for r in parts[s].to_dict("records")])
        res["baseline_" + s] = score_table(parts[s], base)

    feats = F.FEATURES
    model = fit(parts["train"], parts["val"], feats)
    print(f"trained {model.num_trees()} trees (best round {model.best_iteration})")
    for s in ("val", "test"):
        res["model_" + s] = score_table(parts[s], model.predict(parts[s][feats]))

    # ablation: remove one group of evidence at a time, train again, test again
    abl = {}
    for g, cols in F.GROUPS.items():
        fs = [f for f in feats if f not in cols]
        m = fit(parts["train"], parts["val"], fs)
        abl[g] = score_table(parts["test"], m.predict(parts["test"][fs]))
    res["ablation_test"] = abl

    # "Strong" = lowest score limit such that >= 90% of links above it are true (label 2), on VALIDATION
    sv = model.predict(parts["val"][feats])
    order = np.argsort(-sv)
    y = (parts["val"].label.values[order] == 2).astype(float)
    prec = np.cumsum(y) / np.arange(1, len(y) + 1)
    ok = np.where(prec >= 0.90)[0]
    strong = float(sv[order][ok[-1]]) if len(ok) else None
    res["strong_threshold"] = strong
    if strong is not None:
        st = model.predict(parts["test"][feats]) >= strong
        res["strong_on_test"] = {"share_of_pairs": round(float(st.mean()), 4),
                                 "precision": round(float((parts["test"].label.values[st] == 2).mean()), 4)}

    # SHAP-style importance straight from LightGBM (full SHAP comes with the explanations)
    imp = dict(zip(feats, model.feature_importance("gain")))
    res["importance_gain"] = {k: round(float(v), 1) for k, v in sorted(imp.items(), key=lambda kv: -kv[1])}

    os.makedirs(os.path.dirname(os.path.abspath(a.model_out)), exist_ok=True)
    model.save_model(a.model_out)
    json.dump(res, open(a.results_out, "w"), indent=2)

    t = pd.DataFrame({"baseline (hand-set weights)": res["baseline_test"], "LightGBM ranker": res["model_test"]})
    t["difference"] = t.iloc[:, 1] - t.iloc[:, 0]
    print("\nTEST (synthetic cases the model never saw)\n" + t.round(4).to_string())
    print("\nABLATION on test (remove one kind of evidence, train again)")
    print(pd.DataFrame(abl).T.round(4).to_string())
    print("\nstrong threshold:", strong, res.get("strong_on_test"))
    print("\nmost used features:", list(res["importance_gain"])[:6])
    print(f"\nTARGET: NDCG@10 at least 0.03 above the baseline -> "
          f"{res['model_test']['ndcg@10'] - res['baseline_test']['ndcg@10']:+.4f}")


if __name__ == "__main__":
    main()
