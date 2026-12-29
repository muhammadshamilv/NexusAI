# M4 statement reader: results (Phase 2)

M4 reads a written witness statement and tags the useful words: PERSON, COLOUR, CLOTHING, OBJECT,
VEHICLE, PLACE, TIME, ACTION. It never identifies anyone; it only describes ("a black jacket").

## Model and training
- Model: RoBERTa-base token classifier (BIO tags), learning rate 2e-5, batch size 16, up to 10 epochs,
  early stopping on validation F1. Trained on a free Colab T4 GPU in about 3 minutes.
- Training data: 2,501 synthetic sentences (made from templates; whole sentence patterns are held out
  for validation) plus 439 AI-written sentences (`training_extras/`), repeated 3 times. No human test or
  validation sentence is ever used for training; `train.py` refuses to run if one is copied in.
  It also refuses to train on the stress-test file (see below).
- Run it: `python train.py --data-dir <folder>` (see the header of `train.py`).
- Two versions exist:
  - Version 1: 321 AI-written training sentences.
  - Version 2: adds 118 sentences (`ai_written_traps2_train.jsonl`) that teach it which everyday verbs are
    NOT actions, that vehicle parts (tyres, trunk) are not vehicles, that "one of them" is not a person,
    and that "around/about" are not part of a time. Version 2 is the one we carry forward.

## Data and credit
- The human-written sentences come from the open eyewitness-description archive of Nortje and Tredoux
  (CC BY 4.0, https://hdl.handle.net/20.500.12185/683), from the study by Wilson, Seale-Carlise and
  Mickes (2017). 200 sentences were chosen at random: 150 locked as the test set, 50 for validation.
  These sentences are not stored in this repository.
- The stress test (77 sentences) is kept on the author's computer, not in this repository. It is
  AI-written text about places, times, vehicles and actions, supplied by the project author.

## Who labelled what (be honest in the report)
- Human sentences w001 to w020 were labelled by a person (the project author).
- Human sentences w021 to w200 were labelled by an AI assistant following the written labelling guide.
- The stress-test sentences were also labelled by the AI assistant.
- Version 1 scored about the same on both human groups (F1 0.990 on the 20 human-labelled, 0.979 on the
  other 130). This is a small check, and both groups used the same written rules.

## Results
| Check | Version 1 | Version 2 | Target |
|---|---|---|---|
| Entity F1, human test (150 sentences, mostly clothing and colour) | 0.980 | 0.975 | 0.85 |
| Entity F1, human validation (50) | 0.970 | 0.983 | n/a |
| Entity F1, synthetic validation (499, held-out patterns) | 0.998 | 0.994 | n/a |
| Entity F1, stress test (77 AI-written sentences, development check) | 0.717 | 0.927 | n/a |
| Word-list baseline, synthetic validation | 0.301 | 0.301 | n/a |

Version 1 also scored: colour matched to the right item 0.974 (112 of 115) and 7 of 10 negated test
sentences exactly right. These were not repeated for version 2.

The locked test set was scored twice: once for version 1 and once for version 2. Its errors were not used
to write any training sentence.

Stress test per tag, version 2: CLOTHING 1.000, VEHICLE 0.985, PLACE 0.963, TIME 0.971, PERSON 0.949,
COLOUR 0.907, OBJECT 0.895, ACTION 0.400.

## Limits
- The human test is mostly clothing and colour from one staged scenario. Support is tiny for PERSON (6),
  ACTION (8) and PLACE (1), and there are no TIME or VEHICLE examples. So M4 is verified on clothing,
  colour and objects; the other tags are measured only on synthetic data and on the stress test.
- The stress test is not a fair test. The 118 new training sentences were written after seeing its
  errors, and its answer key was corrected twice (hedge words like "around" left out of times; "before",
  "after" and "past" kept inside times). Treat 0.927 as "the fixes worked", not as a score for new text.
- ACTION is still the weak spot: the model never misses a real action but adds extra tags on movement
  verbs ("circled", "sprinted", "handed"). Whether ACTION should stay a short list or cover every
  movement verb is a design decision still open.
- Version 2 sometimes tags modifier words as colours ("dark", "colored", "faded", "striped").
- On the test, version 2 makes more extra tags than version 1 (17 against 13) and misses one item
  (a blazer tagged as a colour). The difference is about one or two sentences.
- The colour-item score uses a simple "nearest item" rule on both the key and the model, so it mostly
  measures tagging. The real linker (spaCy) is built later.
- The baseline has to be scored on the human test set, and a second baseline (untrained GLiNER) is still
  to be added in Phase 8, together with about 30 fresh sentences in the author's own words about places,
  times, vehicles and actions.
