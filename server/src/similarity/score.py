"""How alike two cases are (model M6, brief C9). Plain Python with no database, so every rule is testable.

A fingerprint is a dict: clothing (list of "upper_colour=blue"), actions (ordered list), category, vehicle_type,
vehicle_colour, part_of_day, place_type. The five similarity values are between 0 and 1, or None when they cannot
be worked out (for example the site does not read actions yet). None
adds nothing (an unknown is never treated as a match). The result is a score out of 100."""
import json
from pathlib import Path

NAMES = ["clothing", "actions", "category", "vehicle", "setting"]
HAND_WEIGHTS = [0.30, 0.25, 0.20, 0.15, 0.10]  # brief C9
# Which crime categories count as "related" (our own choice, same as in ml/nexus_ml/m6/fingerprint.py).
RELATED = {frozenset(p) for p in [("theft", "burglary"), ("theft", "robbery"), ("burglary", "robbery"),
                                  ("assault", "robbery"), ("vandalism", "burglary"),
                                  ("abduction", "assault"), ("abduction", "robbery")]}


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def similarities(f: dict, g: dict) -> list[float | None]:
    a, b = set(f.get("clothing", [])), set(g.get("clothing", []))
    clothing = len(a & b) / len(a | b) if a and b else None
    fa, ga = f.get("actions") or [], g.get("actions") or []
    actions = 1 - edit_distance(fa, ga) / max(len(fa), len(ga)) if fa and ga else None
    if f["category"] == g["category"]:
        category = 1.0
    else:
        category = 0.5 if frozenset((f["category"], g["category"])) in RELATED else 0.0
    ft, gt = f.get("vehicle_type"), g.get("vehicle_type")
    if ft is None and gt is None:
        vehicle = None  # no vehicle in either case says nothing about how alike they are
    elif ft != gt:
        vehicle = 0.0
    else:
        fc, gc = f.get("vehicle_colour"), g.get("vehicle_colour")
        vehicle = 0.5 + (0.5 if fc and fc == gc else 0.25 if (fc is None or gc is None) else 0.0)
    parts = [(f.get(k), g.get(k)) for k in ("part_of_day", "place_type") if f.get(k) and g.get(k)]
    setting = sum(x == y for x, y in parts) / len(parts) if parts else None
    return [clothing, actions, category, vehicle, setting]


ACTIONS_READ = False  # the site does not read "arrive, enter, take, leave" yet, so that value is not part of the score


def points(values: list[float | None], weights: list[float]) -> tuple[float, list[float]]:
    """(score out of 100, points each value added). The points add up to the score.
    A value that is unknown for this pair adds nothing (an unknown is never treated as a match). The only value left out
    of the total is the order of actions, because the site cannot read it yet: it would cap every score at 75."""
    counted = [w for n, w in zip(NAMES, weights) if ACTIONS_READ or n != "actions"]
    total = sum(counted)
    each = [0.0 if v is None or (n == "actions" and not ACTIONS_READ) else 100 * w * v / total
            for n, w, v in zip(NAMES, weights, values)]
    return sum(each), each


def load_weights(path) -> tuple[list[float], str]:
    """The trained weights (ml/weights/m6_weights.json) if the file is there and sensible, else the hand-set ones."""
    try:
        data = json.loads(Path(path).read_text())
        weights = [float(w) for w in data["weights"]]
        if len(weights) == len(NAMES) and all(w >= 0 for w in weights) and sum(weights) > 0:
            return weights, "m6 trained"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return HAND_WEIGHTS, "m6 hand-set"
