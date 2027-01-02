# M5 link ranker and M6 case similarity: results

Both models are trained and tested on **made-up (synthetic) cases** from our own generator
(`ml/nexus_ml/m5/synthetic_cases.py`, seed 7, 300 cases: 196 train, 53 validation, 51 test).
A model tested on data from its own generator partly learns the generator. These numbers show that the
method works. They do not show how it will do on real footage. Tests on hand-written cases are still to do
(`ml/nexus_ml/m5/eval_hand_cases.py`).

## M5 link ranker (LightGBM), test cases the model never saw

| Measure | Hand-set weights | LightGBM | Change |
|---|---|---|---|
| NDCG@10 | 0.718 (95% interval 0.692 to 0.746) | 0.937 (0.928 to 0.946) | +0.219 (0.194 to 0.242) |
| MRR (correct links only) | 0.738 | 0.986 | +0.248 |
| Precision@5 (correct links only) | 0.340 | 0.421 | +0.081 |

Target: NDCG@10 at least 0.03 above the hand-set weights. Met (+0.219).
Intervals: 1,000 bootstrap samples, resampling whole cases (queries inside one case are not independent).

### Ablation: remove one kind of evidence, train again (NDCG@10 on test)

| Evidence removed | NDCG@10 | Change from 0.937 |
|---|---|---|
| Picture similarity | 0.755 | -0.182 |
| Attributes (colours, clothing) | 0.906 | -0.031 |
| Time | 0.917 | -0.020 |
| Quality of the reading | 0.933 | -0.004 |
| Place | 0.938 | +0.001 |

"Strong" threshold on validation: a score of 1.51 or more. On test, 9.8% of pairs pass it and 88.7% of
those are true links (aim: at least 90%).

In the site, M5 only orders links of equal strength. The hand-set rules still decide Strong, Moderate and Weak.

## M6 case similarity (logistic regression), 36 test cases that have a similar case

| Measure | Hand-set weights | Learned weights |
|---|---|---|
| Recall@5 | 0.889 | 0.986 |
| MRR | 0.857 | 0.961 |

Learned weights (hand-set in brackets): clothing 0.00 (0.30), actions 0.81 (0.25), category 1.98 (0.20),
vehicle 1.40 (0.15), setting 1.75 (0.10). Clothing got no weight: in made-up cases it did not help tell
families of cases apart. No interval has been computed for M6.

## Repeat the run

From the repository folder, with the `ml` project installed:

    uv run --project ml python ml/nexus_ml/m5/synthetic_cases.py --out ml/data/synthetic/cases.jsonl --taxonomy shared/taxonomy.json
    cd ml/nexus_ml/m5 && uv run --project ../../.. python train_ranker.py --cases ../../data/synthetic/cases.jsonl --model-out ../../weights/m5_ranker.txt --results-out ../../data/synthetic/m5_results.json
    cd ../m6 && uv run --project ../../.. python train_similarity.py --cases ../../data/synthetic/cases.jsonl --weights-out ../../weights/m6_weights.json --results-out ../../data/synthetic/m6_results.json

These numbers come from a fresh run with the default seed. The weights already in the registry were trained
earlier, so a re-run may differ in the last digit.
