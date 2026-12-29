# M4 statement reader: results (Phase 2)

M4 reads a written witness statement and tags the useful words: PERSON, COLOUR, CLOTHING, OBJECT,
VEHICLE, PLACE, TIME, ACTION. It never identifies anyone; it only describes ("a black jacket").

## Model and training
- Model: RoBERTa-base token classifier (BIO tags), learning rate 2e-5, batch size 16, up to 10 epochs,
  early stopping on validation F1. Trained on a free Colab T4 GPU in under 3 minutes.
- Training data: about 2,500 synthetic sentences (made from templates; whole sentence patterns are held out
  for validation) plus 321 AI-written sentences (`training_extras/`), repeated 3 times. No human test or
  validation sentence is ever used for training; `train.py` refuses to run if one is copied in.
- Run it: `python train.py --data-dir <folder>` (see the header of `train.py`).

## Data and credit
- The human-written sentences come from the open eyewitness-description archive of Nortje and Tredoux
  (CC BY 4.0, https://hdl.handle.net/20.500.12185/683), from the study by Wilson, Seale-Carlise and
  Mickes (2017). 200 sentences were chosen at random: 150 locked as the test set, 50 for validation.
  These sentences are not stored in this repository.

## Who labelled what (be honest in the report)
- Sentences w001 to w020 were labelled by a person (the project author).
- Sentences w021 to w200 were labelled by an AI assistant following the written labelling guide.
- The model scored about the same on both groups (F1 0.990 on the 20 human-labelled, 0.979 on the other 130).
  This is a small check, and both groups used the same written rules.

## Results (the locked test set was scored once, after tuning on validation only)
| Check | Result | Target |
|---|---|---|
| Entity F1, human test (150 sentences) | 0.980 (precision 0.962, recall 1.000) | 0.85 |
| Entity F1, human validation (50) | 0.970 | n/a |
| Entity F1, synthetic validation (499, held-out patterns) | 0.998 | n/a |
| Colour matched to the right item, test | 0.974 (112 of 115) | 0.90 |
| Test sentences with a negation word | 7 of 10 exactly right, F1 0.927 | n/a |
| Word-list baseline, synthetic validation | 0.301 | n/a |

## Limits
- The test is mostly clothing and colour from one staged scenario. Support is tiny for PERSON (6),
  ACTION (8) and PLACE (1), and there are no TIME or VEHICLE examples, so those tags are only
  measured on synthetic data.
- Recall is 1.000, so the model never missed a tagged item, but it sometimes adds an extra tag
  (13 of 150 test sentences). A few of these are arguments about the labelling rules.
- The colour-item score uses a simple "nearest item" rule on both the key and the model, so it mostly
  measures tagging. The real linker (spaCy) is built later.
- The baseline was scored on synthetic data; it still has to be scored on the human test set.
- Validation errors were used to write extra training sentences before the test was scored.
  The test set was never used for tuning.
