"""Read a search sentence like "person in a blue hoodie with a black backpack" into what to look for.

Plain Python, no model and no database, so every rule can be tested on its own. The words come from
shared/taxonomy.json (colours, object classes, synonyms) plus a few everyday words listed here.

What it understands: the kind of thing (person, backpack, car ...), colours, and which part each colour
belongs to (top, trousers, bag, or the whole vehicle). What it does not understand yet, and says so:
clothing types (hoodie, jacket), because the computer does not read them from video, and actions
(entering, leaving), because actions are not read yet.
"""
import re

PERSON_WORDS = {"person", "man", "woman", "guy", "boy", "girl", "someone", "people", "pedestrian", "male", "female"}
TOP_WORDS = {"hoodie", "jacket", "shirt", "tshirt", "top", "sweater", "coat", "jumper", "hooded", "sweatshirt", "vest", "tee"}
TYPE_WORDS = {"hoodie", "jacket", "shirt", "tshirt", "sweater", "coat", "jumper", "sweatshirt"}  # a type we cannot read yet
LOWER_WORDS = {"trousers", "jeans", "pants", "shorts", "skirt", "leggings", "trouser"}
BAG_WORDS = {"backpack", "bag", "handbag", "suitcase", "rucksack"}
ACTION_WORDS = {"entering", "leaving", "running", "riding", "driving", "carrying", "walking", "arriving", "enter", "leave", "running"}
VEHICLES = {"car", "bus", "truck", "motorcycle", "bicycle", "motorbike", "bike"}
FILLER = {"a", "an", "the", "in", "with", "wearing", "and", "of", "coloured", "colored", "dark", "light", "carrying", "holding", "on", "his", "her"}
BAG_CLASSES = ["backpack", "handbag", "suitcase"]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower().replace("t-shirt", "tshirt"))


def parse_query(text: str, taxonomy: dict) -> dict:
    """Returns {"classes": [...], "attributes": {...}, "understood": "Person · top blue", "unread": [...]}
    or {"error": "..."} when nothing to look for could be found."""
    synonyms = taxonomy["synonyms"]
    colours = set(taxonomy["colours"]) - {"unknown", "mixed"}
    classes = set(taxonomy["object_classes"])
    words = [synonyms.get(w, w) for w in _words(text)]

    has_person = any(w in PERSON_WORDS for w in words)
    bag_word = next((w for w in words if w in BAG_WORDS), None)
    vehicle = next((synonyms.get(w, w) for w in words if w in VEHICLES or synonyms.get(w, w) in classes - {"person"} - set(BAG_CLASSES)), None)
    wears = any(w in TOP_WORDS | LOWER_WORDS for w in words)
    if wears and vehicle:
        return {"error": "A top or trousers colour only makes sense for a person."}
    if wears:
        has_person = True  # "blue hoodie", or "black backpack and blue top": a person wearing and carrying

    attributes: dict = {}
    unattached: list[str] = []
    for i, word in enumerate(words):
        if word not in colours:
            continue
        nxt = next((w for w in words[i + 1 : i + 3] if w not in FILLER and w not in colours), None)
        if nxt in TOP_WORDS:
            attributes["upper_colour"] = word
        elif nxt in LOWER_WORDS:
            attributes["lower_colour"] = word
        elif nxt in BAG_WORDS:
            attributes["carried_colour" if has_person else "colour"] = word
        elif nxt is not None and (nxt in VEHICLES or synonyms.get(nxt, nxt) in classes):
            attributes["colour"] = word
        else:
            unattached.append(word)

    if has_person:
        object_classes = ["person"]
    elif bag_word:
        object_classes = [bag_word] if bag_word in BAG_CLASSES else BAG_CLASSES
    elif vehicle:
        object_classes = [vehicle]
    else:
        return {"error": "Say what you are looking for, for example a person, a backpack or a car."}

    if not attributes:
        return {"error": "Add a colour, for example “blue hoodie” or “white car”. Colours are what the computer can read now."}

    unread = []
    if any(w in TYPE_WORDS for w in words):
        unread.append("clothing types like hoodie or jacket are not read yet, so only the colour was searched")
    if any(w in ACTION_WORDS for w in words):
        unread.append("actions like entering or leaving are not read yet")
    if unattached:
        unread.append(f"the colour {unattached[0]} was not tied to anything, so it was left out")

    parts = [object_classes[0].capitalize() if len(object_classes) == 1 else "Bag"]
    for name, label in (("upper_colour", "top"), ("lower_colour", "trousers"), ("carried_colour", "bag"), ("colour", "colour")):
        if name in attributes:
            parts.append(f"{label} {attributes[name]}")
    return {"classes": object_classes, "attributes": attributes, "understood": " · ".join(parts), "unread": unread}
