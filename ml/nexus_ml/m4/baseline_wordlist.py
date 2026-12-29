"""M4 baseline: tag words by looking them up in a list built from the taxonomy.

No learning happens here. It is the simplest method that could work, so that
the trained model has a number to beat.
"""
import json
from collections import Counter
from pathlib import Path

from seqeval.metrics import classification_report, f1_score

ROOT = Path(__file__).resolve().parents[3]  # the NexusAI folder
TAXONOMY = ROOT / "shared" / "taxonomy.json"
VALIDATION = ROOT / "ml" / "data" / "synthetic" / "val.jsonl"

SKIP = {"other", "unknown", "none", "mixed"}
VEHICLES = {"bicycle", "car", "motorcycle", "bus", "truck"}
TAG_FOR_KEY = {
    "colours": "COLOUR",
    "upper_types": "CLOTHING",
    "lower_types": "CLOTHING",
    "headwear": "CLOTHING",
    "carried": "OBJECT",
    "actions": "ACTION",
}


def build_word_list(taxonomy):
    """Turn the taxonomy into a dictionary like {"hoodie": "CLOTHING"}."""
    words = {}

    def add(value, tag):
        if value in SKIP:
            return
        for piece in value.split("_"):  # "skirt_or_dress" -> skirt, dress
            if piece != "or":
                words[piece.lower()] = tag

    for key, tag in TAG_FOR_KEY.items():
        for value in taxonomy.get(key, []):
            add(value, tag)
    for value in taxonomy.get("object_classes", []):
        if value == "person":
            add(value, "PERSON")
        elif value in VEHICLES:
            add(value, "VEHICLE")
        else:
            add(value, "OBJECT")
    return words


def predict(tokens, words):
    """Give each word its tag if it is in the list, otherwise O (outside)."""
    labels = []
    for token in tokens:
        tag = words.get(token.lower())
        labels.append("O" if tag is None else "B-" + tag)
    return labels


def main():
    taxonomy = json.loads(TAXONOMY.read_text())
    words = build_word_list(taxonomy)
    print("words known per tag:", dict(Counter(words.values())))

    gold, predicted = [], []
    for line in VALIDATION.read_text().splitlines():
        row = json.loads(line)
        gold.append(row["labels"])
        predicted.append(predict(row["tokens"], words))

    print("validation sentences:", len(gold))
    print(classification_report(gold, predicted, digits=3, zero_division=0))
    print(f"overall entity F1: {f1_score(gold, predicted, zero_division=0):.3f}")


if __name__ == "__main__":
    main()
