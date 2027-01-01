"""Suggest links between what a statement says and what a camera or picture shows.

Plain Python with no database, so every rule can be tested on its own. This is the hand-set
"baseline" scoring from the brief (C8, step 1). The trained ranker can replace `score_pair` later.

The rules, in one place:
 1. Side A is a statement item. Side B is an item from a video or picture. Never two statements.
 2. A negated description ("he was not wearing a helmet") never makes a link.
 3. The kind of thing must match (person with person, backpack with backpack, car with car).
 4. A link needs at least one matching description. Time alone never makes a link.
 5. A colour that is "unknown" or "mixed" is left out of the comparison. It is not a mismatch.
 6. A mismatch is shown, never hidden, and it caps the link at Weak.
 7. Strength is a word, never a percentage.
"""
import math
from datetime import datetime
from zoneinfo import ZoneInfo

MODEL_VERSION = "baseline-1"
WEIGHTS = {"attributes": 0.30, "time": 0.20, "quality": 0.05}  # from the brief, with empty parts left out
PER_GROUP = 5  # best links kept for one statement item against one piece of evidence
IST = ZoneInfo("Asia/Kolkata")

BAGS = {"backpack", "handbag", "suitcase"}
UNKNOWN = {None, "", "unknown", "mixed"}

# (attribute name, comparison code, words used in the sentence)
PERSON_PARTS = [
    ("upper_colour", "upper_match", "Top colour"),
    ("lower_colour", "lower_match", "Trousers colour"),
]


def known(value) -> bool:
    return value not in UNKNOWN


def value_of(attributes: dict, name: str):
    found = attributes.get(name)
    return found.get("value") if isinstance(found, dict) else None


def clock(moment: datetime) -> str:
    local = moment.astimezone(IST)
    return local.strftime("%-I:%M %p").lower()


def span_text(start: datetime, end: datetime | None) -> str:
    if end is None or end == start:
        return clock(start)
    return f"{clock(start)} to {clock(end)}"


def time_closeness(a_start, a_end, b_start, b_end):
    """1 if the two time ranges overlap, else exp(-minutes apart / 15). None if either is unknown."""
    if a_start is None or b_start is None:
        return None, None
    a_end, b_end = a_end or a_start, b_end or b_start
    gap = (max(a_start, b_start) - min(a_end, b_end)).total_seconds() / 60
    if gap <= 0:
        return 1.0, 0.0
    return math.exp(-gap / 15), gap


def _kind_word(other: dict) -> str:
    return "picture" if other["source"] == "image" else "video"


def _pointer(other: dict) -> dict:
    return {"type": "box" if other["source"] == "image" else "moment", "observation_id": other["id"]}


def _compare_attributes(stmt: dict, other: dict) -> list[dict]:
    """Each comparable description as {code, label, said, seen, agrees}. Unknown values are left out."""
    rows = []
    sa, oa = stmt["attributes"], other["attributes"]
    if stmt["object_class"] == "person":
        for name, code, label in PERSON_PARTS:
            said, seen = value_of(sa, name), value_of(oa, name)
            if known(said) and known(seen):
                rows.append({"code": code, "label": label, "said": said, "seen": seen, "agrees": said == seen})
        said = value_of(sa, "carried_colour")  # "a black bag": compare with bags seen carried by this person
        seen_bags = [value_of(c["attributes"], "colour") for c in other.get("children", []) if c["object_class"] in BAGS]
        seen_bags = [c for c in seen_bags if known(c)]
        if known(said) and seen_bags:
            match = said in seen_bags
            rows.append({"code": "carried_match", "label": "Bag colour", "said": said,
                         "seen": said if match else seen_bags[0], "agrees": match})
    else:
        said, seen = value_of(sa, "colour"), value_of(oa, "colour")
        if known(said) and known(seen):
            code = "carried_match" if stmt["object_class"] in BAGS else "vehicle_colour_match"
            label = f"{stmt['object_class'].capitalize()} colour"
            rows.append({"code": code, "label": label, "said": said, "seen": seen, "agrees": said == seen})
    return rows


def compare(stmt: dict, other: dict) -> dict | None:
    """Compare one statement item with one item from a camera or picture. None means: no link."""
    if stmt["is_negated"] or stmt["object_class"] != other["object_class"]:
        return None
    rows = _compare_attributes(stmt, other)
    agree = [r for r in rows if r["agrees"]]
    clash = [r for r in rows if not r["agrees"]]
    if not agree:  # rule 4: needs at least one matching description
        return None

    closeness, gap = time_closeness(stmt["starts_at"], stmt["ends_at"], other["starts_at"], other["ends_at"])
    quality = min(1.0, max(0.0, other["confidence"]))

    parts = {"attributes": len(agree) / len(rows), "quality": quality}
    if closeness is not None:
        parts["time"] = closeness
    total = sum(WEIGHTS[p] for p in parts)
    share = {p: WEIGHTS[p] / total for p in parts}  # each part's share of the score
    score = sum(share[p] * parts[p] for p in parts)

    word = _kind_word(other)
    reasons = []
    for row in rows:
        weight = share["attributes"] / len(rows) if row["agrees"] else 0.0
        if row["agrees"]:
            text = f"{row['label']}: the statement says {row['said']}, and the {word} shows {row['seen']}"
        else:
            text = f"{row['label']} differs: the statement says {row['said']}, the {word} shows {row['seen']}"
        reasons.append({"code": row["code"], "kind": "support" if row["agrees"] else "conflict",
                        "supports": row["agrees"], "text": text, "weight": weight, "pointer": _pointer(other)})

    if closeness is None:
        why = ("The statement gives no single time" if stmt["starts_at"] is None
               else f"This {word} has no recording time")
        reasons.append({"code": "time_unknown", "kind": "note", "supports": False,
                        "text": f"{why}, so times were not compared", "weight": 0.0, "pointer": None})
    else:
        seen_at, said_at = span_text(other["starts_at"], other["ends_at"]), span_text(stmt["starts_at"], stmt["ends_at"])
        if closeness >= 0.5:
            kind, text = "support", f"Times agree: the {word} shows it at {seen_at}, the statement says {said_at}"
        elif closeness >= 0.1:
            kind, text = "note", f"The times are about {round(gap)} minutes apart: the statement says {said_at}, the {word} shows {seen_at}"
        else:
            kind, text = "conflict", f"The times are far apart: the statement says {said_at}, the {word} shows {seen_at}"
        reasons.append({"code": "time_closeness", "kind": kind, "supports": kind == "support", "text": text,
                        "weight": share["time"] * closeness, "pointer": _pointer(other)})

    reasons.append({"code": "quality", "kind": "note", "supports": False, "weight": share["quality"] * quality,
                    "text": ("The detection is clear" if quality >= 0.6 else "The detection is uncertain, so this match is less reliable"),
                    "pointer": _pointer(other)})
    if stmt["is_uncertain"]:
        reasons.append({"code": "witness_uncertain", "kind": "note", "supports": False, "weight": 0.0,
                        "text": "The witness was not sure about this detail",
                        "pointer": {"type": "span", "observation_id": stmt["id"],
                                    "text_start": stmt["text_start"], "text_end": stmt["text_end"]}})

    strength = _strength(len(agree), bool(clash), closeness, stmt["is_uncertain"])
    values = {
        "class_match": 1, "attributes_compared": len(rows),
        **{r["code"]: 1 if r["agrees"] else 0 for r in rows},
        "time_closeness": None if closeness is None else round(closeness, 4),
        "detection_confidence": round(quality, 4), "witness_uncertain": int(stmt["is_uncertain"]),
    }
    return {"score": round(score, 4), "strength": strength, "values": values, "reasons": reasons}


def _strength(agreeing: int, has_clash: bool, closeness, uncertain: bool) -> str:
    if has_clash:
        return "weak"
    if closeness is not None and closeness < 0.1:
        return "weak"  # it matches, but the times are far apart
    times_agree = closeness is not None and closeness >= 0.5
    level = "strong" if (times_agree or agreeing >= 2) else "moderate"
    if uncertain and level == "strong":
        level = "moderate"  # a witness who was not sure never gives a Strong link
    return level


def find_links(statement_items: list[dict], other_items: list[dict]) -> list[dict]:
    """All suggested links. statement_items and other_items are plain dicts (see tests)."""
    found = []
    for stmt in statement_items:
        best: dict = {}
        for other in other_items:
            result = compare(stmt, other)
            if result is None:
                continue
            best.setdefault(other["evidence_id"], []).append((result, other))
        for group in best.values():
            group.sort(key=lambda pair: (pair[0]["score"], pair[1]["confidence"]), reverse=True)
            for result, other in group[:PER_GROUP]:
                found.append({"a": stmt, "b": other, **result})
    return found
