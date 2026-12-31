"""Turns the words M4 found into observations, using plain rules. No model, no database.

    drafts, unmapped = spans_to_drafts(text, spans)

A span is a dict: {"tag", "text", "start", "end", "confidence"}.
Rules, in order:
  1. Split into sentences. A colour is joined to the item that comes right after it
     ("blue hoodie and black backpack" -> blue hoodie, black backpack; never black hoodie).
  2. Words become taxonomy values (rucksack -> backpack, gray -> grey).
  3. A cue like "not" or "without" just before an item marks it negated; "maybe" marks it uncertain.
  4. Names of people are never copied into an observation.
Words that are not in the taxonomy (a knife, a phone) are returned in `unmapped`, never dropped quietly.
"""
import re
from dataclasses import dataclass, field

from .utils import load_taxonomy

WORD = re.compile(r"[\w'-]+")
SENTENCE_END = re.compile(r"[.!?;\n]")
# Words that may sit between a colour and its item: "blue and white striped hoodie".
LINKING = {"and", "&", "with", "a", "an", "the", "of", "his", "her", "their", "some", "plain", "light", "dark",
           "bright", "pale", "striped", "checked", "checkered", "long", "short", "sleeved", "hooded", "zip",
           "zipped", "baggy", "loose", "tight", "thick", "thin", "old", "new", "full", "half", "sleeveless"}

NEGATION_CUES = {"not", "no", "never", "without", "none", "nothing", "wasn't", "wasnt", "weren't", "werent",
                 "didn't", "didnt", "hadn't", "hadnt", "isn't", "isnt", "don't", "dont", "doesn't", "doesnt"}
DOUBT_CUES = {"maybe", "perhaps", "possibly", "probably", "might", "seemed", "looked", "think", "thought",
              "guess", "unsure", "unclear", "somewhat", "kind", "sort"}
CLAUSE_BREAKS = {"but", "however", "although", "though", "while", "whereas"}
CUE_WINDOW = 5  # how many words before an item are searched for a cue

# clothing word -> (group, taxonomy value). Unknown clothing is reported, not guessed.
UPPER = {"hoodie": "hoodie", "hooded": "hoodie", "jacket": "jacket", "coat": "jacket", "blazer": "jacket",
         "windcheater": "jacket", "shirt": "shirt", "t-shirt": "shirt", "tshirt": "shirt", "tee": "shirt",
         "top": "shirt", "kurta": "shirt", "polo": "shirt", "sweater": "other", "jumper": "other",
         "sweatshirt": "other", "vest": "other"}
LOWER = {"trousers": "trousers", "pants": "trousers", "jeans": "trousers", "slacks": "trousers",
         "shorts": "shorts", "skirt": "skirt_or_dress", "dress": "skirt_or_dress"}
HEADWEAR = {"helmet": "helmet", "hat": "hat", "cap": "hat", "beanie": "hat"}
BAG_OBJECTS = {"backpack": "backpack", "rucksack": "backpack", "knapsack": "backpack",
               "handbag": "handbag", "purse": "handbag", "suitcase": "suitcase", "luggage": "suitcase"}
GENERIC_BAG = {"bag", "bags", "satchel", "tote"}
VEHICLES = {"car": "car", "taxi": "car", "cab": "car", "van": "car", "pickup": "car", "jeep": "car", "suv": "car",
            "sedan": "car", "motorcycle": "motorcycle", "motorbike": "motorcycle", "scooter": "motorcycle",
            "bus": "bus", "truck": "truck", "lorry": "truck", "bicycle": "bicycle", "cycle": "bicycle"}


@dataclass
class ObservationDraft:
    object_class: str
    attributes: dict
    text_start: int
    text_end: int
    confidence: float
    is_negated: bool = False
    is_uncertain: bool = False


@dataclass
class _Item:
    span: dict
    word: str
    colours: list = field(default_factory=list)  # colour spans joined to this item
    cue_start: int = 0  # where the words (colour first) of this item begin


def _words(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text)]


def _sentence_of(text: str, position: int) -> int:
    return len(SENTENCE_END.findall(text[:position]))


def colour_value(colour_text: str, taxonomy: dict) -> str:
    """One taxonomy colour, 'mixed' for two different colours, 'unknown' if no word is a known colour."""
    known, synonyms = set(taxonomy["colours"]), taxonomy.get("synonyms", {})
    found = []
    for word in _words(colour_text):
        word = synonyms.get(word, word)
        if word in known and word not in ("mixed", "unknown") and word not in found:
            found.append(word)
    if not found:
        return "unknown"
    return found[0] if len(found) == 1 else "mixed"


def _cue_flags(text: str, start: int, sentence_start: int) -> tuple[bool, bool]:
    """Look at the few words just before an item for a negation or a doubt."""
    before = _words(text[sentence_start:start])
    for index in range(len(before) - 1, -1, -1):  # stop at "but", "however", ...
        if before[index] in CLAUSE_BREAKS:
            before = before[index + 1 :]
            break
    window = before[-CUE_WINDOW:]
    negated = any(w in NEGATION_CUES or w.endswith("n't") for w in window)
    uncertain = any(w in DOUBT_CUES for w in window)
    return negated, uncertain


def spans_to_drafts(text: str, spans: list[dict], taxonomy: dict | None = None):
    taxonomy = taxonomy or load_taxonomy()
    synonyms = taxonomy.get("synonyms", {})
    ordered = sorted(spans, key=lambda s: s["start"])
    drafts: list[ObservationDraft] = []
    unmapped: list[dict] = []

    by_sentence: dict[int, list[dict]] = {}
    for span in ordered:
        by_sentence.setdefault(_sentence_of(text, span["start"]), []).append(span)

    for sentence_spans in by_sentence.values():
        first_start = min(s["start"] for s in sentence_spans)
        sentence_start = max((m.end() for m in SENTENCE_END.finditer(text[:first_start])), default=0)
        items = [_Item(s, s["text"].lower().strip()) for s in sentence_spans if s["tag"] in ("CLOTHING", "OBJECT", "VEHICLE")]

        # 1. Join each group of colours to the item that comes right after it.
        pending: list[dict] = []
        for span in sentence_spans:
            if span["tag"] == "COLOUR":
                pending.append(span)
            elif span["tag"] in ("CLOTHING", "OBJECT", "VEHICLE"):
                item = next(i for i in items if i.span is span)
                if pending:
                    gap = text[pending[-1]["end"] : span["start"]]
                    if all(w in LINKING for w in _words(gap)):
                        item.colours = pending
                pending = []
            else:  # a place, time or action span breaks the colour group
                pending = []
        items = _join_bag_words(text, items)
        for item in items:
            first = item.colours[0]["start"] if item.colours else item.span["start"]
            item.cue_start = first
            word = synonyms.get(item.word.split()[-1], item.word.split()[-1])
            colour = colour_value(" ".join(c["text"] for c in item.colours), taxonomy) if item.colours else None
            parts = [item.span["confidence"]] + [c["confidence"] for c in item.colours]
            confidence = round(sum(parts) / len(parts), 3)
            negated, uncertain = _cue_flags(text, first, sentence_start)
            end = item.span["end"]

            def attribute(value):
                return {"value": value, "confidence": item.span["confidence"]}

            def colour_attribute():
                return {"value": colour, "confidence": round(sum(c["confidence"] for c in item.colours) / len(item.colours), 3)}

            attributes: dict = {}
            object_class = None
            tag = item.span["tag"]
            if tag == "CLOTHING":
                object_class = "person"
                if word in UPPER:
                    attributes["upper_type"] = attribute(UPPER[word])
                    if colour:
                        attributes["upper_colour"] = colour_attribute()
                elif word in LOWER:
                    attributes["lower_type"] = attribute(LOWER[word])
                    if colour:
                        attributes["lower_colour"] = colour_attribute()
                elif word in HEADWEAR:
                    attributes["headwear"] = attribute(HEADWEAR[word])
                    if colour:
                        attributes["headwear_colour"] = colour_attribute()
                else:
                    object_class = None
            elif tag == "OBJECT":
                if word in BAG_OBJECTS:
                    object_class = BAG_OBJECTS[word]
                    if colour:
                        attributes["colour"] = colour_attribute()
                elif word in GENERIC_BAG:
                    object_class = "person"  # a bag of unknown kind is something the person carries
                    attributes["carried"] = attribute("bag")
                    if colour:
                        attributes["carried_colour"] = colour_attribute()
                elif word in taxonomy["object_classes"]:
                    object_class = word
                    if colour:
                        attributes["colour"] = colour_attribute()
            elif tag == "VEHICLE":
                if word in VEHICLES:
                    object_class = VEHICLES[word]
                    if colour:
                        attributes["colour"] = colour_attribute()

            if object_class is None:
                unmapped.append({"tag": tag, "text": item.span["text"], "start": item.span["start"], "end": end})
                continue
            drafts.append(ObservationDraft(
                object_class=object_class, attributes=attributes, text_start=first, text_end=end,
                confidence=confidence, is_negated=negated, is_uncertain=uncertain or _doubt_inside(text, first, end),
            ))
    return drafts, unmapped


def _join_bag_words(text: str, items: list) -> list:
    """"red tote bag" is ONE bag, but the model tags "tote" and "bag" as two objects. Join a bag word that
    sits right next to another bag word, so a single bag is never counted twice."""
    joined: list[_Item] = []
    for item in items:
        before = joined[-1] if joined else None
        if (
            before is not None
            and before.span["tag"] == item.span["tag"] == "OBJECT"
            and before.word.split()[-1] in GENERIC_BAG
            and item.word.split()[-1] in GENERIC_BAG | set(BAG_OBJECTS)
            and not text[before.span["end"] : item.span["start"]].strip(" -")
        ):
            before.span = {
                **before.span,
                "text": text[before.span["start"] : item.span["end"]],
                "end": item.span["end"],
                "confidence": round((before.span["confidence"] + item.span["confidence"]) / 2, 3),
            }
            before.word = f"{before.word} {item.word}"
            continue
        joined.append(item)
    return joined


def _doubt_inside(text: str, start: int, end: int) -> bool:
    return any(w in DOUBT_CUES for w in _words(text[start:end]))
