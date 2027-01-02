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
 6b. White and grey, and black and grey, are easy to confuse on camera (sunlight, shadow). They are a
     "close" match: it counts as half a match, says so in its reason, and keeps the link at Moderate
     at most. It is not a mismatch. (Measured by hand on real clips: "said grey, really white" was
     the most common colour mistake.)
 7. Strength is a word, never a percentage.
 8. Night and infrared video has no readable colour. When a witness gave a colour, the video explicitly could not
    read one (value "unknown"), the kind of thing is the same and the times agree, the link is still suggested, but
    it is always Weak and it says that it rests on the kind of thing and the time only. Search does not do this.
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


# Pairs the colour reader often mixes up. The computer has one "grey" for light and dark grey alike.
LOOK_ALIKES = {frozenset({"white", "grey"}), frozenset({"black", "grey"})}


def match_kind(said, seen) -> str | None:
    """"exact", "close" (easily confused on camera) or None (a real difference)."""
    if said == seen:
        return "exact"
    return "close" if frozenset({said, seen}) in LOOK_ALIKES else None


def known(value) -> bool:
    return value not in UNKNOWN


def value_of(attributes: dict, name: str):
    found = attributes.get(name)
    return found.get("value") if isinstance(found, dict) else None


def _checked(attributes: dict, name: str) -> bool:
    found = attributes.get(name)
    return bool(isinstance(found, dict) and found.get("checked"))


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
                kind = match_kind(said, seen)
                rows.append({"code": code, "label": label, "said": said, "seen": seen,
                             "agrees": kind is not None, "close": kind == "close", "checked": _checked(oa, name)})
        said = value_of(sa, "carried_colour")  # "a black bag": compare with bags seen carried by this person
        seen_bags = [value_of(c["attributes"], "colour") for c in other.get("children", []) if c["object_class"] in BAGS]
        seen_bags = [c for c in seen_bags if known(c)]
        if known(said) and seen_bags:
            kinds = [match_kind(said, c) for c in seen_bags]
            best = "exact" if "exact" in kinds else ("close" if "close" in kinds else None)
            seen = said if best == "exact" else (seen_bags[kinds.index("close")] if best == "close" else seen_bags[0])
            rows.append({"code": "carried_match", "label": "Bag colour", "said": said, "seen": seen,
                         "agrees": best is not None, "close": best == "close"})
    else:
        said, seen = value_of(sa, "colour"), value_of(oa, "colour")
        if known(said) and known(seen):
            code = "carried_match" if stmt["object_class"] in BAGS else "vehicle_colour_match"
            label = f"{stmt['object_class'].capitalize()} colour"
            kind = match_kind(said, seen)
            rows.append({"code": code, "label": label, "said": said, "seen": seen,
                         "agrees": kind is not None, "close": kind == "close", "checked": _checked(oa, "colour")})
    return rows


def _colour_unreadable(stmt: dict, other: dict) -> bool:
    """True when the statement names a colour that the video explicitly could not read (night, infrared)."""
    names = ("upper_colour", "lower_colour") if stmt["object_class"] == "person" else ("colour",)
    return any(known(value_of(stmt["attributes"], n)) and value_of(other["attributes"], n) == "unknown" for n in names)


def _night_link(stmt: dict, other: dict, voice: str) -> dict | None:
    """Rule 8. A Weak link from kind and time only, when the time clearly agrees."""
    closeness, _ = time_closeness(stmt["starts_at"], stmt["ends_at"], other["starts_at"], other["ends_at"])
    if closeness is None or closeness < 0.5:
        return None
    word = _kind_word(other)
    quality = min(1.0, max(0.0, other["confidence"]))
    reasons = [
        {"code": "colour_unreadable", "kind": "note", "supports": False, "weight": 0.0, "pointer": _pointer(other),
         "text": (f"The {word} has no readable colour (dark or infrared), so this is matched by the kind of thing and the time only. "
                  f"Check it by eye")},
        {"code": "time_closeness", "kind": "support", "supports": True, "weight": 0.0, "pointer": _pointer(other),
         "text": (f"Times agree: the {word} shows it at {span_text(other['starts_at'], other['ends_at'])}, "
                  f"{voice} says {span_text(stmt['starts_at'], stmt['ends_at'])}")},
    ]
    values = {"class_match": 1, "attributes_compared": 0, "time_closeness": round(closeness, 4),
              "detection_confidence": round(quality, 4), "witness_uncertain": int(stmt["is_uncertain"]), "colour_unreadable": 1}
    return {"score": round(0.3 * (0.8 * closeness + 0.2 * quality), 4), "strength": "weak", "values": values, "reasons": reasons}


def compare(stmt: dict, other: dict, voice: str = "the statement", unreadable_links: bool = False) -> dict | None:
    """Compare one statement item (or a search, with voice="your search") with one item from a camera or
    picture. None means: no link."""
    if stmt["is_negated"] or stmt["object_class"] != other["object_class"]:
        return None
    rows = _compare_attributes(stmt, other)
    agree = [r for r in rows if r["agrees"]]
    clash = [r for r in rows if not r["agrees"]]
    if not agree:  # rule 4: needs at least one matching description
        if unreadable_links and not rows and _colour_unreadable(stmt, other):
            return _night_link(stmt, other, voice)  # rule 8
        return None
    weight_of = lambda r: 0.5 if r.get("close") else 1.0  # a close match is half a match
    agreeing = sum(weight_of(r) for r in agree)
    any_close = any(r.get("close") for r in agree)

    closeness, gap = time_closeness(stmt["starts_at"], stmt["ends_at"], other["starts_at"], other["ends_at"])
    quality = min(1.0, max(0.0, other["confidence"]))

    parts = {"attributes": agreeing / len(rows), "quality": quality}
    if closeness is not None:
        parts["time"] = closeness
    total = sum(WEIGHTS[p] for p in parts)
    share = {p: WEIGHTS[p] / total for p in parts}  # each part's share of the score
    score = sum(share[p] * parts[p] for p in parts)

    word = _kind_word(other)
    reasons = []
    for row in rows:
        weight = share["attributes"] / len(rows) * weight_of(row) if row["agrees"] else 0.0
        if row.get("close"):
            text = (f"{row['label']} is close: {voice} says {row['said']}, the {word} shows {row['seen']}. "
                    "These two are easy to confuse on camera, so this counts as half a match")
        elif row["agrees"]:
            text = f"{row['label']}: {voice} says {row['said']}, and the {word} shows {row['seen']}"
        else:
            text = f"{row['label']} differs: {voice} says {row['said']}, the {word} shows {row['seen']}"
        if row.get("checked"):
            text += f" (a person checked this {word} colour)"
        reasons.append({"code": row["code"], "kind": "support" if row["agrees"] else "conflict",
                        "supports": row["agrees"], "text": text, "weight": weight, "pointer": _pointer(other)})

    if closeness is None:
        why = (f"{voice[0].upper()}{voice[1:]} gives no single time" if stmt["starts_at"] is None
               else f"This {word} has no recording time")
        reasons.append({"code": "time_unknown", "kind": "note", "supports": False,
                        "text": f"{why}, so times were not compared", "weight": 0.0, "pointer": None})
    else:
        seen_at, said_at = span_text(other["starts_at"], other["ends_at"]), span_text(stmt["starts_at"], stmt["ends_at"])
        if closeness >= 0.5:
            kind, text = "support", f"Times agree: the {word} shows it at {seen_at}, {voice} says {said_at}"
        elif closeness >= 0.1:
            kind, text = "note", f"The times are about {round(gap)} minutes apart: {voice} says {said_at}, the {word} shows {seen_at}"
        else:
            kind, text = "conflict", f"The times are far apart: {voice} says {said_at}, the {word} shows {seen_at}"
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

    strength = _strength(agreeing, bool(clash), closeness, stmt["is_uncertain"], any_close)
    values = {
        "class_match": 1, "attributes_compared": len(rows),
        **{r["code"]: (weight_of(r) if r["agrees"] else 0) for r in rows},
        "time_closeness": None if closeness is None else round(closeness, 4),
        "detection_confidence": round(quality, 4), "witness_uncertain": int(stmt["is_uncertain"]),
    }
    return {"score": round(score, 4), "strength": strength, "values": values, "reasons": reasons}


def _strength(agreeing: float, has_clash: bool, closeness, uncertain: bool, any_close: bool = False) -> str:
    if has_clash:
        return "weak"
    if closeness is not None and closeness < 0.1:
        return "weak"  # it matches, but the times are far apart
    times_agree = closeness is not None and closeness >= 0.5
    level = "strong" if (times_agree or agreeing >= 2) else "moderate"
    if (uncertain or any_close) and level == "strong":
        level = "moderate"  # a witness who was not sure, or a look-alike colour, never gives a Strong link
    return level


def _matched(values: dict) -> float:
    """How much of what was said matches: 1 for an exact colour, 0.5 for a look-alike colour, 0 for a difference."""
    return sum(v for k, v in values.items() if k.endswith("_match") and k != "class_match" and v is not None)


STRENGTH_ORDER = {"strong": 0, "moderate": 1, "weak": 2}


def find_links(statement_items: list[dict], other_items: list[dict], ranker=None) -> list[dict]:
    """All suggested links. statement_items and other_items are plain dicts (see tests).

    With a trained ranker (correlation/ranker.py) each link also gets `values["m5_score"]`, and the best
    PER_GROUP links are chosen and ordered by it inside each strength and among equally good matches (Strong first, then Moderate,
    then Weak; an exact colour before a look-alike one). The strength itself and the reasons always come from the rules above, never from the ranker."""
    found = []
    for stmt in statement_items:
        best: dict = {}
        for other in other_items:
            result = compare(stmt, other, unreadable_links=True)
            if result is None:
                continue
            if ranker is not None:
                result["values"]["m5_score"] = round(ranker.score_values(result["values"]), 4)
            best.setdefault(other["evidence_id"], []).append((result, other))
        for group in best.values():
            if ranker is None:
                group.sort(key=lambda pair: (pair[0]["score"], pair[1]["confidence"]), reverse=True)
            else:
                # Strength first, then how many descriptions really match (an exact colour beats a look-alike one), and only
                # then the trained ranker. So M5 decides between candidates that match equally well, never against the rules.
                group.sort(key=lambda pair: (-STRENGTH_ORDER[pair[0]["strength"]], _matched(pair[0]["values"]),
                                             pair[0]["values"]["m5_score"], pair[1]["confidence"]), reverse=True)
            for result, other in group[:PER_GROUP]:
                found.append({"a": stmt, "b": other, **result})
    return found
