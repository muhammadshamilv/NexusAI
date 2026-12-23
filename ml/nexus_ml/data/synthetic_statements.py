"""Make fake witness statements with a label on every word.

Run from the ml/ folder:
    uv run python -m nexus_ml.data.synthetic_statements
"""
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # the NexusAI folder
OUT_DIR = ROOT / "ml" / "data" / "synthetic"
TOTAL = 3000

taxonomy = json.loads((ROOT / "shared" / "taxonomy.json").read_text())

# Colours come from the taxonomy, so the AI and the rest of the project agree.
COLOURS = [c for c in taxonomy["colours"] if c not in ("mixed", "unknown")]
COLOURS += [w for w, c in taxonomy["synonyms"].items() if c in COLOURS]  # gray, navy

# slot name -> (label it gets, words it can be filled with)
SLOTS = {
    "PERSON": ("PERSON", ["a man", "a woman", "a person", "someone", "the man",
                          "the woman", "a tall man", "a short woman"]),
    "COLOUR": ("COLOUR", COLOURS),
    "CLOTHING": ("CLOTHING", ["hoodie", "jacket", "shirt", "t-shirt", "coat",
                              "jeans", "trousers", "shorts", "skirt", "dress"]),
    "HEADWEAR": ("CLOTHING", ["helmet", "hat", "cap"]),
    "OBJECT": ("OBJECT", ["backpack", "rucksack", "handbag", "bag", "suitcase"]),
    "VEHICLE": ("VEHICLE", ["car", "motorcycle", "motorbike", "bike", "bus",
                            "truck", "van", "bicycle"]),
    "PLACE": ("PLACE", ["the main entrance", "the car park", "the bus stop",
                        "the platform", "the shop", "the side door",
                        "the petrol station", "the corner"]),
    "TIME": ("TIME", ["10:15", "about 9 pm", "quarter past five", "3:40 pm",
                      "around midnight", "half past eight", "7 in the morning"]),
    "MOVE": ("ACTION", ["ran towards", "ran away from", "entered", "left",
                        "arrived at", "walked past"]),
    "CARRYING": ("ACTION", ["carrying", "holding"]),
    "RODE": ("ACTION", ["rode", "drove", "got into"]),
}

# A pattern is a sentence with holes. {NAME} is a hole that gets filled.
PATTERNS = [
    "{PERSON} in a {COLOUR} {CLOTHING} {MOVE} {PLACE} at {TIME} .",
    "At {TIME} , {PERSON} wearing a {COLOUR} {CLOTHING} {MOVE} {PLACE} .",
    "I saw {PERSON} in a {COLOUR} {CLOTHING} near {PLACE} .",
    "{PERSON} was {CARRYING} a {COLOUR} {OBJECT} .",
    "{PERSON} with a {COLOUR} {OBJECT} {MOVE} {PLACE} .",
    "{PERSON} {RODE} a {COLOUR} {VEHICLE} at {TIME} .",
    "A {COLOUR} {VEHICLE} was parked at {PLACE} .",
    "{PERSON} left in a {COLOUR} {VEHICLE} .",
    "{PERSON} was wearing a {COLOUR} {CLOTHING} and {COLOUR} {CLOTHING} .",
    "Near {PLACE} I noticed {PERSON} {CARRYING} a {OBJECT} .",
    "{PERSON} was not wearing a {HEADWEAR} .",
    "{PERSON} had no {OBJECT} with them .",
    "I did not see a {COLOUR} {OBJECT} .",
    "{PERSON} was not {CARRYING} a {OBJECT} at {TIME} .",
    "I think {PERSON} wore a {COLOUR} {CLOTHING} , maybe {COLOUR} , I am not sure .",
    "It might have been a {COLOUR} {VEHICLE} , I could not tell .",
    "Maybe {PERSON} {MOVE} {PLACE} around {TIME} .",
    "{PERSON} , {COLOUR} {CLOTHING} , {COLOUR} {OBJECT} , {MOVE} {PLACE} .",
]
# These whole patterns are never used for training. They test new sentence shapes.
VALIDATION_PATTERNS = {2, 13, 16}


def words(text):
    return re.findall(r"[\w:'-]+|[^\w\s]", text)


def fill(pattern, rng):
    tokens, labels = [], []
    for part in re.split(r"(\{[A-Z]+\})", pattern):
        if part.startswith("{"):
            label, choices = SLOTS[part[1:-1]]
            piece = words(rng.choice(choices))
            tokens += piece
            labels += ["B-" + label] + ["I-" + label] * (len(piece) - 1)
        else:
            piece = words(part)
            tokens += piece
            labels += ["O"] * len(piece)
    return tokens, labels


def mess_up(tokens, rng):
    """Real people make spelling mistakes and sometimes type in lower case."""
    tokens = list(tokens)
    for i, t in enumerate(tokens):
        if t.isalpha() and len(t) > 4 and rng.random() < 0.05:
            j = rng.randrange(len(t) - 1)
            tokens[i] = t[:j] + t[j + 1] + t[j] + t[j + 2:]
    if rng.random() < 0.2:
        tokens = [t.lower() for t in tokens]
    return tokens


def main():
    rng = random.Random(42)  # same seed = same data every time
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train, val = [], []
    for n in range(TOTAL):
        p = n % len(PATTERNS)
        tokens, labels = fill(PATTERNS[p], rng)
        row = {"tokens": mess_up(tokens, rng), "labels": labels, "pattern": p}
        (val if p in VALIDATION_PATTERNS else train).append(row)
    for name, rows in (("train", train), ("val", val)):
        with open(OUT_DIR / f"{name}.jsonl", "w") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
    print(f"train: {len(train)} sentences, validation: {len(val)} sentences")
    print(f"saved in {OUT_DIR}\n")
    for row in train[:3] + val[:2]:
        print(" ".join(f"{t}/{l}" if l != "O" else t
                       for t, l in zip(row["tokens"], row["labels"])))


if __name__ == "__main__":
    main()
