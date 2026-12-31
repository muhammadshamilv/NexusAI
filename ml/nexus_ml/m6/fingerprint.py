"""Case fingerprints and the five similarity values for M6 (brief section C9).

A FINGERPRINT holds only behaviour, never names or identities:
  clothing/objects seen, the order of actions, crime category, vehicle,
  part of the day and type of place.

The five similarity values (all between 0 and 1):
  1 clothing    shared features / all features (Jaccard)
  2 actions     1 - edit distance / longer length
  3 category    same 1.0, related 0.5, different 0
  4 vehicle     type and colour agree
  5 setting     part of day and type of place agree (half each)

Fingerprints here are built from what the system could really know, WITH mistakes
(missed or extra actions, unknown or wrong colours), made repeatably from the case id.
"""
import json
import random
import zlib

SIM_NAMES = ["clothing", "actions", "category", "vehicle", "setting"]
HAND_WEIGHTS = [0.30, 0.25, 0.20, 0.15, 0.10]          # brief C9

ACTIONS = ["arrive", "enter", "leave", "carry", "run", "ride", "drive", "break", "threaten", "take"]
DAYPARTS = ["night", "morning", "afternoon", "evening"]
PLACES = ["shop", "street", "car park", "school", "station"]
# which crime categories count as "related" (our own choice, written in the report)
RELATED = {frozenset(p) for p in [("theft", "burglary"), ("theft", "robbery"), ("burglary", "robbery"),
                                  ("assault", "robbery"), ("vandalism", "burglary"),
                                  ("abduction", "assault"), ("abduction", "robbery")]}


def fingerprint(case):
    rng = random.Random(zlib.crc32(("fp" + case["case_id"]).encode()))
    st = case["story"]
    actions = [a for a in st["actions"] if rng.random() > 0.10]            # a step was missed
    if rng.random() < 0.10:                                                 # a step was added by mistake
        actions.insert(rng.randrange(len(actions) + 1), rng.choice(ACTIONS))
    clothing = set()
    for o in case["observations"]:                                          # what the statements said
        if o["kind"] == "statement" and o["cls"] == "person":
            for k, v in o["attrs"].items():
                if v not in (None, "none"):
                    clothing.add(f"{k}={v}")
    vt = st["vehicle_type"]
    if rng.random() < 0.05:
        vt = rng.choice(["motorcycle", "car", None])
    vc = st.get("vehicle_colour") if vt else None
    if vc and rng.random() < 0.20:
        vc = None                                                           # colour unknown
    elif vc and rng.random() < 0.10:
        vc = rng.choice(["black", "white", "red", "blue", "grey", "green"])  # colour wrong
    return {"case_id": case["case_id"], "family_id": case["family_id"], "split": case["split"],
            "clothing": sorted(clothing), "actions": actions, "category": st["crime_category"],
            "vehicle_type": vt, "vehicle_colour": vc,
            "part_of_day": st["part_of_day"] if rng.random() < 0.90 else rng.choice(DAYPARTS),
            "place_type": st["place_type"] if rng.random() < 0.90 else rng.choice(PLACES)}


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def similarities(f, g):
    """The five values for two fingerprints, in the order of SIM_NAMES."""
    a, b = set(f["clothing"]), set(g["clothing"])
    clothing = len(a & b) / len(a | b) if (a | b) else 0.0
    longest = max(len(f["actions"]), len(g["actions"]), 1)
    actions = 1 - edit_distance(f["actions"], g["actions"]) / longest
    if f["category"] == g["category"]:
        category = 1.0
    else:
        category = 0.5 if frozenset((f["category"], g["category"])) in RELATED else 0.0
    if f["vehicle_type"] is None and g["vehicle_type"] is None:
        vehicle = 1.0
    elif f["vehicle_type"] != g["vehicle_type"]:
        vehicle = 0.0
    else:
        vehicle = 0.5 + (0.5 if (f["vehicle_colour"] and f["vehicle_colour"] == g["vehicle_colour"])
                         else 0.25 if (f["vehicle_colour"] is None or g["vehicle_colour"] is None) else 0.0)
    setting = 0.5 * (f["part_of_day"] == g["part_of_day"]) + 0.5 * (f["place_type"] == g["place_type"])
    return [clothing, actions, category, vehicle, setting]


def load_fingerprints(cases_path):
    return [fingerprint(json.loads(line)) for line in open(cases_path)]
