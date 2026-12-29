"""M4 statement reader: train a RoBERTa-base token classifier (BIO tags).

Run on Colab:
  python train.py --data-dir /content                          train, score on validation sets
  python train.py --data-dir /content --smoke                  tiny 1-epoch check
  python train.py --data-dir /content --eval-only --stress-file X.jsonl   NO training: also score an extra file
  python train.py --data-dir /content --eval-only --final      NO training: load the saved model and
                                                               score the locked human test set ONCE

Data files expected in --data-dir:
  train.jsonl                   synthetic training sentences
  val.jsonl                     synthetic validation sentences (held-out patterns)
  ai_written_*.jsonl            AI-written sentences, TRAINING ONLY (all files matching are used)
  human_labelled_full.jsonl     human-written: split "val" (50) and "test" (150, locked)

Every run also writes small files  predictions_<set>.jsonl  (tokens, gold tags, predicted tags),
so extra metrics can be computed later without keeping the big model.
"""
import argparse
import glob
import json
import os
import random

TAGS = ["PERSON", "COLOUR", "CLOTHING", "OBJECT", "VEHICLE", "PLACE", "TIME", "ACTION"]
LABELS = ["O"] + [f"{p}-{t}" for t in TAGS for p in ("B", "I")]
LABEL2ID = {l: i for i, l in enumerate(LABELS)}
ID2LABEL = {i: l for l, i in LABEL2ID.items()}


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_rows(rows, name):
    for r in rows:
        assert len(r["tokens"]) == len(r["labels"]), f"{name}: length mismatch"
        for l in r["labels"]:
            assert l in LABEL2ID, f"{name}: unknown label {l}"


def load_all(data_dir, extra_repeat=3):
    p = lambda n: os.path.join(data_dir, n)
    synth_train = read_jsonl(p("train.jsonl"))
    synth_val = read_jsonl(p("val.jsonl"))
    ai_files = sorted(f for f in glob.glob(p("ai_written_*.jsonl")) if "stress" not in os.path.basename(f))
    assert ai_files, "no ai_written_*.jsonl files found"
    ai_extra = [r for f in ai_files for r in read_jsonl(f)]
    human = read_jsonl(p("human_labelled_full.jsonl"))
    human_val = [r for r in human if r["split"] == "val"]
    human_test = [r for r in human if r["split"] == "test"]
    for rows, name in [(synth_train, "train"), (synth_val, "val"), (ai_extra, "ai"),
                       (human_val, "human_val"), (human_test, "human_test")]:
        check_rows(rows, name)
    # safety: no training sentence may be identical to a human validation/test sentence
    key = lambda r: tuple(t.lower() for t in r["tokens"])
    human_keys = {key(r) for r in human}
    leaks = [r for r in synth_train + ai_extra if key(r) in human_keys]
    assert not leaks, f"{len(leaks)} training sentence(s) are copies of human val/test sentences"
    # safety: the stress test must never be trained on
    for sf in glob.glob(p("*stress*.jsonl")):
        sk = {key(r) for r in read_jsonl(sf) if "tokens" in r}
        bad = [r for r in synth_train + ai_extra if key(r) in sk]
        assert not bad, f"{len(bad)} training sentence(s) are copies of stress-test sentences ({os.path.basename(sf)})"
    print("ai-written files used:", [os.path.basename(f) for f in ai_files], "->", len(ai_extra), "sentences")
    pron = {"he", "she", "they", "him", "her", "them"}
    n_pron = sum(1 for r in synth_train for t, l in zip(r["tokens"], r["labels"])
                 if t.lower() in pron and l != "O")
    print("pronouns tagged as entities in synthetic train.jsonl:", n_pron)
    return {
        "train": synth_train + ai_extra * extra_repeat,   # hand-written sentences repeated, never any human test sentence
        "val_synth": synth_val,
        "val_human": human_val,
        "test_human": human_test,
    }


def align_labels(word_ids, labels):
    """One label per sub-token: the first piece of a word keeps the word's label,
    other pieces and special tokens get -100 (ignored by the loss)."""
    out, prev = [], None
    for w in word_ids:
        if w is None:
            out.append(-100)
        elif w != prev:
            out.append(LABEL2ID[labels[w]])
        else:
            out.append(-100)
        prev = w
    return out


def to_tags(pred_ids, label_ids):
    """Turn model output into tag strings, one list per sentence, ignoring -100 positions."""
    y_true, y_pred = [], []
    for p_row, l_row in zip(pred_ids, label_ids):
        t, q = [], []
        for p, l in zip(p_row, l_row):
            if l != -100:
                t.append(ID2LABEL[int(l)])
                q.append(ID2LABEL[int(p)])
        y_true.append(t)
        y_pred.append(q)
    return y_true, y_pred


def prediction_rows(rows, y_pred):
    """Pair every sentence with its gold and predicted tags (padding with O if a long sentence was cut)."""
    out = []
    for r, pred in zip(rows, y_pred):
        pred = list(pred) + ["O"] * (len(r["tokens"]) - len(pred))
        out.append({"id": r.get("id"), "tokens": r["tokens"], "gold": r["labels"],
                    "pred": pred[:len(r["tokens"])]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=".")
    ap.add_argument("--out-dir", default="m4_model")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--extra-repeat", type=int, default=3, help="how many times to repeat the AI-written sentences")
    ap.add_argument("--smoke", action="store_true", help="tiny 1-epoch run to check everything works")
    ap.add_argument("--eval-only", action="store_true", help="do not train: load the model in --out-dir and score it")
    ap.add_argument("--final", action="store_true", help="also score the locked human test set")
    ap.add_argument("--stress-file", default=None, help="optional extra .jsonl to score (e.g. the AI-written stress test)")
    a = ap.parse_args()

    import numpy as np
    import torch
    from seqeval.metrics import classification_report, f1_score
    from transformers import (AutoModelForTokenClassification, AutoTokenizer,
                              DataCollatorForTokenClassification, EarlyStoppingCallback,
                              Trainer, TrainingArguments, set_seed)

    set_seed(42)
    random.seed(42)
    data = load_all(a.data_dir, a.extra_repeat)
    if a.smoke:
        data["train"] = data["train"][:64]
        data["val_synth"] = data["val_synth"][:32]
        a.epochs = 1
    print({k: len(v) for k, v in data.items()})

    tok = AutoTokenizer.from_pretrained(a.out_dir if a.eval_only else "roberta-base", add_prefix_space=True)

    class DS(torch.utils.data.Dataset):
        def __init__(self, rows):
            self.rows = rows
        def __len__(self):
            return len(self.rows)
        def __getitem__(self, i):
            r = self.rows[i]
            enc = tok(r["tokens"], is_split_into_words=True, truncation=True, max_length=128)
            enc["labels"] = align_labels(enc.word_ids(), r["labels"])
            return enc

    def compute_metrics(ep):
        y_true, y_pred = to_tags(np.argmax(ep.predictions, axis=2), ep.label_ids)
        return {"f1": f1_score(y_true, y_pred)}

    collator = DataCollatorForTokenClassification(tok)
    if a.eval_only:
        model = AutoModelForTokenClassification.from_pretrained(a.out_dir)
        trainer = Trainer(model=model, args=TrainingArguments(
            output_dir="eval_tmp", per_device_eval_batch_size=32, report_to="none"),
            data_collator=collator)
    else:
        model = AutoModelForTokenClassification.from_pretrained(
            "roberta-base", num_labels=len(LABELS), id2label=ID2LABEL, label2id=LABEL2ID)
        # early stopping watches synthetic-val + human-val together
        val_all = DS(data["val_synth"] + data["val_human"])
        args = TrainingArguments(
            output_dir=a.out_dir, learning_rate=2e-5, per_device_train_batch_size=16,
            per_device_eval_batch_size=32, num_train_epochs=a.epochs, weight_decay=0.01,
            eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True,
            metric_for_best_model="f1", greater_is_better=True, save_total_limit=1,
            logging_steps=20, report_to="none", seed=42)
        trainer = Trainer(
            model=model, args=args, train_dataset=DS(data["train"]), eval_dataset=val_all,
            data_collator=collator, compute_metrics=compute_metrics,
            callbacks=[EarlyStoppingCallback(early_stopping_patience=2)])
        trainer.train()

    def report(rows, name, file_tag):
        out = trainer.predict(DS(rows))
        y_true, y_pred = to_tags(np.argmax(out.predictions, axis=2), out.label_ids)
        print(f"\n===== {name}: {len(rows)} sentences, entity F1 = {f1_score(y_true, y_pred):.3f} =====")
        print(classification_report(y_true, y_pred, digits=3, zero_division=0))
        with open(f"predictions_{file_tag}.jsonl", "w", encoding="utf-8") as f:
            for row in prediction_rows(rows, y_pred):
                f.write(json.dumps(row) + "\n")

    report(data["val_synth"], "SYNTHETIC validation (held-out patterns)", "val_synth")
    report(data["val_human"], "HUMAN validation (50)", "val_human")
    if a.final:
        report(data["test_human"], "HUMAN TEST (locked until the end)", "test_human")
    else:
        print("\nTest set not touched (run with --eval-only --final once, at the very end).")

    if a.stress_file:
        stress = read_jsonl(a.stress_file)
        check_rows(stress, "stress")
        report(stress, "AI-WRITTEN STRESS TEST (not the official test)", "stress")

    if not a.eval_only:
        trainer.save_model(a.out_dir)
        tok.save_pretrained(a.out_dir)
        print("saved to", a.out_dir)
    print("prediction files:", sorted(glob.glob("predictions_*.jsonl")))


if __name__ == "__main__":
    main()
