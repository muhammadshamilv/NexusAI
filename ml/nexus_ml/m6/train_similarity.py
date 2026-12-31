"""Train and test the case-similarity model M6 (logistic regression, brief C9).

  1. make a fingerprint for every synthetic case
  2. baseline = the hand-set weights (0.30 0.25 0.20 0.15 0.10)
  3. train logistic regression on PAIRS: same family (1) against everything else (0),
     including the hard wrong answers (same crime category, different behaviour).
     Weights may NOT be negative.
  4. for every case in a split, rank all OTHER cases of that split; report Recall@5 and MRR
  5. show the weights: each weight times its value IS the explanation (scale 0 to 100)

Usage:
  python train_similarity.py --cases ml/data/synthetic/cases.jsonl \
      --weights-out ml/weights/m6_weights.json --results-out ml/data/synthetic/m6_results.json
"""
import argparse
import json
import warnings
from itertools import combinations

import numpy as np
from scipy.optimize import minimize

import fingerprint as FP

warnings.filterwarnings("ignore")
from ranx import Qrels, Run, evaluate  # noqa: E402


def pairs(fps):
    X, y = [], []
    for f, g in combinations(fps, 2):
        X.append(FP.similarities(f, g))
        y.append(int(f["family_id"] == g["family_id"] and f["family_id"].startswith("fam")))
    return np.array(X), np.array(y)


def fit_logistic(X, y, l2=0.01):
    """Weights >= 0 (no negative weights), intercept free. Positives weighted up (they are rare)."""
    sw = np.where(y == 1, (y == 0).sum() / max((y == 1).sum(), 1), 1.0)
    sw = sw / sw.mean()

    def loss(p):
        w, b = p[:-1], p[-1]
        z = X @ w + b
        ll = np.logaddexp(0, z) - y * z                      # log loss, stable
        g = 1 / (1 + np.exp(-z)) - y
        grad = np.concatenate([X.T @ (sw * g) / len(y) + 2 * l2 * w, [np.sum(sw * g) / len(y)]])
        return np.mean(sw * ll) + l2 * np.sum(w * w), grad

    p0 = np.zeros(X.shape[1] + 1)
    res = minimize(loss, p0, jac=True, method="L-BFGS-B", bounds=[(0, None)] * X.shape[1] + [(None, None)])
    return res.x[:-1], res.x[-1]


def evaluate_split(fps, score_fn):
    qrels, run = {}, {}
    for f in fps:
        rel = {g["case_id"]: 1 for g in fps if g is not f and f["family_id"] == g["family_id"]
               and f["family_id"].startswith("fam")}
        if not rel:
            continue                                         # a lone case has no similar case to find
        qrels[f["case_id"]] = rel
        run[f["case_id"]] = {g["case_id"]: float(score_fn(FP.similarities(f, g))) for g in fps if g is not f}
    r = evaluate(Qrels.from_dict(qrels), Run.from_dict(run), ["recall@5", "mrr"])
    return {k: round(float(v), 4) for k, v in r.items()}, len(qrels)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", required=True)
    ap.add_argument("--weights-out", default="m6_weights.json")
    ap.add_argument("--results-out", default="m6_results.json")
    a = ap.parse_args()

    fps = FP.load_fingerprints(a.cases)
    parts = {s: [f for f in fps if f["split"] == s] for s in ("train", "val", "test")}
    for s, p in parts.items():
        print(f"{s:5s}: {len(p)} cases")
    X, y = pairs(parts["train"])
    print(f"training pairs: {len(y)}, same-family pairs: {int(y.sum())}")
    w, b = fit_logistic(X, y)

    hand = np.array(FP.HAND_WEIGHTS)
    res = {"weights": dict(zip(FP.SIM_NAMES, map(float, w))), "intercept": float(b), "hand_weights": dict(zip(FP.SIM_NAMES, FP.HAND_WEIGHTS))}
    for s in ("val", "test"):
        res["baseline_" + s], n = evaluate_split(parts[s], lambda v: float(np.dot(hand, v)))
        res["model_" + s], _ = evaluate_split(parts[s], lambda v: float(np.dot(w, v) + b))
        res["n_queries_" + s] = n
    json.dump(res, open(a.results_out, "w"), indent=2)
    json.dump({"names": FP.SIM_NAMES, "weights": list(map(float, w)), "intercept": float(b)}, open(a.weights_out, "w"), indent=2)

    print("\nWEIGHTS   (hand-set -> learned)")
    for n_, h_, l_ in zip(FP.SIM_NAMES, FP.HAND_WEIGHTS, w):
        print(f"  {n_:9s} {h_:.2f} -> {l_:.2f}")
    print(f"\nTEST ({res['n_queries_test']} cases that have a similar case to find)")
    for k in ("recall@5", "mrr"):
        print(f"  {k:9s} hand-set {res['baseline_test'][k]:.3f}   learned {res['model_test'][k]:.3f}")
    print(f"VALIDATION ({res['n_queries_val']} cases)")
    for k in ("recall@5", "mrr"):
        print(f"  {k:9s} hand-set {res['baseline_val'][k]:.3f}   learned {res['model_val'][k]:.3f}")


if __name__ == "__main__":
    main()
