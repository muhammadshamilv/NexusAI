"""Make synthetic investigation cases for the evidence ranker (M5) and case similarity (M6).

Each case first gets a HIDDEN STORY (who wore what, when they passed each camera).
Observations (camera sightings and witness statements) are then made from that
story WITH realistic mistakes: missed detections, wrong colours, clocks that are
off, vague witnesses. Because we know the story, we know which links are true.

IMPORTANT (be honest in the report): a model tested on data from its own
generator partly learns the generator. So the headline number must also be shown
on cases written BY HAND by people who did not write this file.

Usage:
  python synthetic_cases.py --out ml/data/synthetic/cases.jsonl
  python synthetic_cases.py --out cases.jsonl --taxonomy shared/taxonomy.json --seed 7
"""
import argparse
import json
import math
import os
import random
import zlib

import numpy as np

DIM = 24

# Values from the brief (A5). If shared/taxonomy.json is given, it is used instead.
DEFAULT_TAX = {
    "colours": ["black", "blue", "brown", "green", "grey", "orange", "pink", "purple",
                "red", "white", "yellow", "mixed", "unknown"],
    "upper_types": ["hoodie", "jacket", "shirt", "other", "unknown"],
    "lower_types": ["trousers", "shorts", "skirt_or_dress", "unknown"],
    "carried": ["backpack", "bag", "none", "unknown"],
    "headwear": ["helmet", "hat", "none", "unknown"],
    "actions": ["arrive", "enter", "leave", "carry", "run", "ride", "drive", "break",
                "threaten", "take"],
}

# crime category -> typical order of actions
BEHAVIOURS = {
    "theft": ["arrive", "enter", "take", "leave"],
    "burglary": ["arrive", "break", "enter", "take", "leave"],
    "robbery": ["arrive", "threaten", "take", "run"],
    "assault": ["arrive", "threaten", "run"],
    "vandalism": ["arrive", "break", "run"],
}
PLACE_TYPES = ["shop", "street", "car park", "school", "station"]
DIRECTIONS = ["north", "south", "east", "west"]


def load_tax(path):
    tax = dict(DEFAULT_TAX)
    if path:
        tax.update({k: v for k, v in json.load(open(path)).items() if k in DEFAULT_TAX})
    unk = ("unknown", "mixed")
    return {
        "colours": [c for c in tax["colours"] if c not in unk],
        "upper": [c for c in tax["upper_types"] if c != "unknown"],
        "lower": [c for c in tax["lower_types"] if c != "unknown"],
        "carried": [c for c in tax["carried"] if c not in ("none", "unknown")],
        "headwear": [c for c in tax["headwear"] if c not in ("none", "unknown")],
        "actions": tax["actions"],
    }


# ---------- stand-in embeddings (the real system uses SigLIP and MiniLM) ----------
def slot_vec(slot, value, salt=""):
    rs = np.random.RandomState(zlib.crc32(f"{salt}{slot}={value}".encode()) & 0x7FFFFFFF)
    v = rs.normal(size=DIM)
    return v / np.linalg.norm(v)


SLOT_W = {"upper_colour": 1.0, "upper_type": 0.7, "lower_colour": 1.0, "lower_type": 0.7,
          "carried": 0.8, "carried_colour": 0.6, "headwear": 0.8, "headwear_colour": 0.6,
          "vehicle_colour": 1.0, "class": 1.0}


def attr_vec(attrs, cls, salt=""):
    v = slot_vec("class", cls, salt) * SLOT_W["class"]
    for k, w in SLOT_W.items():
        if k != "class" and attrs.get(k) not in (None, "none"):
            v = v + w * slot_vec(k, attrs[k], salt)
    return v


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def noise(rs, sigma):
    return unit(rs.normal(size=DIM)) * sigma


# ---------- the hidden story ----------
def rand_appearance(rng, T):
    carried = rng.choice(["backpack", "bag", "none", "none"])
    headwear = rng.choice(["helmet", "hat", "none", "none", "none"])
    return {
        "upper_colour": rng.choice(T["colours"]), "upper_type": rng.choice(T["upper"]),
        "lower_colour": rng.choice(T["colours"]), "lower_type": rng.choice(T["lower"]),
        "carried": carried,
        "carried_colour": rng.choice(T["colours"]) if carried != "none" else None,
        "headwear": headwear,
        "headwear_colour": rng.choice(T["colours"]) if headwear != "none" else None,
    }


def lookalike(rng, T, app):
    """A passer-by who shares most of the suspect's clothes (a hard wrong answer)."""
    a = dict(app)
    for slot in rng.sample(["upper", "lower", "carried", "headwear"], rng.choice([1, 2])):
        fresh = rand_appearance(rng, T)
        if slot in ("upper", "lower"):
            a[slot + "_colour"] = rng.choice([c for c in T["colours"] if c != app[slot + "_colour"]])
        else:
            a[slot], a[slot + "_colour"] = fresh[slot], fresh[slot + "_colour"]
    return a


def other(rng, choices, value):
    pool = [c for c in choices if c != value]
    return rng.choice(pool) if pool else value


def observe_attrs(rng, T, app, p_miss, p_err):
    """Turn TRUE clothes into what a camera or witness reports (with mistakes)."""
    out = {}
    for slot, pool in (("upper", T["upper"]), ("lower", T["lower"])):
        c, t = app[slot + "_colour"], app[slot + "_type"]
        out[slot + "_colour"] = None if rng.random() < p_miss else (other(rng, T["colours"], c) if rng.random() < p_err else c)
        out[slot + "_type"] = None if rng.random() < p_miss * 1.2 else (other(rng, pool, t) if rng.random() < p_err * 1.2 else t)
    for slot, pool in (("carried", T["carried"] + ["none"]), ("headwear", T["headwear"] + ["none"])):
        v = app[slot]
        if rng.random() < p_miss:
            out[slot], out[slot + "_colour"] = None, None
            continue
        if rng.random() < p_err:
            v = other(rng, pool, v)
        out[slot] = v
        col = app[slot + "_colour"] if app[slot] != "none" else None
        if v == "none":
            out[slot + "_colour"] = None
        elif rng.random() < p_miss:
            out[slot + "_colour"] = None
        elif col is None or rng.random() < p_err:
            out[slot + "_colour"] = rng.choice(T["colours"])
        else:
            out[slot + "_colour"] = col
    return out


EMPTY_ATTRS = {k: None for k in ["upper_colour", "upper_type", "lower_colour", "lower_type",
                                 "carried", "carried_colour", "headwear", "headwear_colour",
                                 "vehicle_colour"]}


def make_story(rng, T, family=None):
    if family is None:
        cat = rng.choice(list(BEHAVIOURS))
        actions = list(BEHAVIOURS[cat])
        if rng.random() < 0.4:                       # same category, different behaviour
            actions = [a for a in actions if rng.random() > 0.2] or actions
            actions.insert(rng.randrange(len(actions) + 1), rng.choice(T["actions"]))
        place = rng.choice(PLACE_TYPES)
        vehicle_type = rng.choice(["motorcycle", "car", None, None])
        hour = rng.choice([8, 10, 12, 15, 18, 21, 23, 2])
    else:
        cat, actions, place, vehicle_type, hour = (family[k] for k in
                                                   ("category", "actions", "place", "vehicle", "hour"))
    story = {"crime_category": cat, "actions": actions, "place_type": place,
             "vehicle_type": vehicle_type, "start_hour": hour}
    story["part_of_day"] = ("night" if hour >= 21 or hour < 5 else "morning" if hour < 12
                            else "afternoon" if hour < 18 else "evening")
    return story


def make_case(case_id, family_id, rng, rs, T, family=None):
    story = make_story(rng, T, family)
    night = story["part_of_day"] == "night"
    T_c = story["start_hour"] * 60 + rng.uniform(0, 50)            # crime time (minutes)
    suspect = rand_appearance(rng, T)
    story["suspect"] = suspect
    s_dir = rng.choice(DIRECTIONS)
    s_veh_col = rng.choice(T["colours"]) if story["vehicle_type"] else None
    story["vehicle_colour"] = s_veh_col

    # cameras: camera 0 is near the scene, others further away
    ncam = rng.choice([3, 3, 4])
    cams = []
    for i in range(ncam):
        dist = rng.uniform(30, 120) if i == 0 else rng.uniform(150, 700)
        ang = rng.uniform(0, 2 * math.pi)
        cams.append({"id": f"cam{i}", "x": dist * math.cos(ang), "y": dist * math.sin(ang),
                     "clock_offset": rng.gauss(0, rng.choice([1, 2, 5]))})

    people = [{"key": "s", "app": suspect, "dir": s_dir, "vehicle": s_veh_col,
               "vtype": story["vehicle_type"], "visits": []}]
    t = T_c + rng.uniform(0, 4)
    for c in cams:
        people[0]["visits"].append((c, t))
        t += rng.uniform(2, 9)
    for j in range(rng.randint(6, 12)):                              # passers-by
        app = lookalike(rng, T, suspect) if rng.random() < 0.35 else rand_appearance(rng, T)
        vt = rng.choice(["motorcycle", "car"]) if rng.random() < 0.25 else None
        p = {"key": f"d{j}", "app": app, "dir": rng.choice(DIRECTIONS),
             "vehicle": rng.choice(T["colours"]) if vt else None, "vtype": vt, "visits": []}
        for c in rng.sample(cams, rng.choice([1, 1, 2, 3][:min(4, ncam + 1)])):
            p["visits"].append((c, T_c + rng.uniform(-25, 35)))
        people.append(p)

    obs, nid = [], [0]

    def add(**kw):
        o = {"id": f"o{nid[0]}"}
        o.update(kw)
        nid[0] += 1
        obs.append(o)
        return o

    # camera sightings
    for p in people:
        for c, tt in p["visits"]:
            if rng.random() < 0.08:                                  # missed detection
                continue
            crop_h = rng.uniform(40, 300)
            hn = crop_h / 300
            p_miss = 0.08 + 0.25 * (1 - hn)
            p_err = 0.05 + 0.25 * (1 - hn) + (0.08 if night else 0)
            attrs = observe_attrs(rng, T, p["app"], p_miss, p_err)
            attrs["vehicle_colour"] = None
            track = rng.uniform(2, 20)
            ts = tt + c["clock_offset"]
            emb = unit(attr_vec({k: p["app"][k] for k in p["app"]}, "person")
                       + 0.8 * slot_vec("identity", f"{case_id}-{p['key']}")
                       + noise(rs, 0.4 + 1.0 * (1 - hn)))
            known_dir = rng.random() < 0.6
            d = (p["dir"] if rng.random() < 0.9 else rng.choice(DIRECTIONS)) if known_dir else None
            add(evidence=c["id"], kind="camera", identity=p["key"], owner=p["key"], cls="person",
                attrs=attrs, t_start=ts, t_end=ts + track / 60, x=c["x"] + rng.gauss(0, 5),
                y=c["y"] + rng.gauss(0, 5), direction=d, det_conf=min(0.99, 0.35 + 0.6 * hn * rng.uniform(0.7, 1.1)),
                crop_h=crop_h, track_s=track, uncertain=None, emb=[round(x, 3) for x in emb])
            if p["vtype"] and rng.random() < 0.85:                   # the vehicle they use
                va = dict(EMPTY_ATTRS)
                va["vehicle_colour"] = (None if rng.random() < 0.1 else
                                        other(rng, T["colours"], p["vehicle"]) if rng.random() < p_err else p["vehicle"])
                vemb = unit(attr_vec({"vehicle_colour": p["vehicle"]}, p["vtype"])
                            + 0.8 * slot_vec("identity", f"{case_id}-{p['key']}-veh") + noise(rs, 0.4 + 1.0 * (1 - hn)))
                add(evidence=c["id"], kind="camera", identity=p["key"] + "_v", owner=p["key"], cls=p["vtype"],
                    attrs=va, t_start=ts, t_end=ts + track / 60, x=c["x"], y=c["y"], direction=d,
                    det_conf=min(0.99, 0.35 + 0.6 * hn), crop_h=crop_h, track_s=track, uncertain=None,
                    emb=[round(x, 3) for x in vemb])

    # witness statements about the suspect
    for w in range(rng.choice([1, 2, 3])):
        unc = rng.random() < 0.35
        detail = rng.uniform(0.35, 0.9)
        p_err = 0.06 + (0.20 if unc else 0)
        attrs = observe_attrs(rng, T, suspect, 1 - detail, p_err)
        attrs["vehicle_colour"] = None
        centre = T_c + rng.gauss(0, 4 * (1 + unc))
        width = 5 + (10 if unc else 0)
        known_dir = rng.random() < 0.25
        d = (s_dir if rng.random() < 0.9 else rng.choice(DIRECTIONS)) if known_dir else None
        stated = {k: v for k, v in attrs.items()}
        emb = unit(attr_vec(stated, "person") + noise(rs, 0.3 + 0.7 * (1 if unc else 0.4)))
        etxt = unit(attr_vec(stated, "person", salt="text") + noise(rs, 0.3 + 0.5 * (1 if unc else 0.4)))
        add(evidence=f"stmt{w}", kind="statement", identity="s", owner="s", cls="person", attrs=attrs,
            t_start=centre - width, t_end=centre + width, x=rng.gauss(0, 60), y=rng.gauss(0, 60),
            direction=d, det_conf=None, crop_h=None, track_s=None, uncertain=int(unc),
            emb=[round(x, 3) for x in emb], emb_text=[round(x, 3) for x in etxt])
        if story["vehicle_type"] and rng.random() < 0.6:
            va = dict(EMPTY_ATTRS)
            va["vehicle_colour"] = (None if rng.random() < 0.15 else
                                    other(rng, T["colours"], s_veh_col) if rng.random() < p_err else s_veh_col)
            vemb = unit(attr_vec(va, story["vehicle_type"]) + noise(rs, 0.5))
            vtxt = unit(attr_vec(va, story["vehicle_type"], salt="text") + noise(rs, 0.4))
            add(evidence=f"stmt{w}", kind="statement", identity="s_v", owner="s", cls=story["vehicle_type"],
                attrs=va, t_start=centre - width, t_end=centre + width, x=rng.gauss(0, 60), y=rng.gauss(0, 60),
                direction=None, det_conf=None, crop_h=None, track_s=None, uncertain=int(unc),
                emb=[round(x, 3) for x in vemb], emb_text=[round(x, 3) for x in vtxt])

    return {"case_id": case_id, "family_id": family_id, "story": story, "cameras": cams,
            "observations": obs}


def make_all(n_families, n_single, seed, tax_path=None):
    rng, rs = random.Random(seed), np.random.RandomState(seed)
    T = load_tax(tax_path)
    groups = []                                   # each group = one family (1 or 3 cases)
    for f in range(n_families):
        fam = {"category": rng.choice(list(BEHAVIOURS))}
        fam["actions"] = list(BEHAVIOURS[fam["category"]])
        fam.update(place=rng.choice(PLACE_TYPES), vehicle=rng.choice(["motorcycle", "car", None]),
                   hour=rng.choice([8, 10, 12, 15, 18, 21, 23, 2]))
        groups.append((f"fam{f}", fam, 3))
    for s in range(n_single):
        groups.append((f"solo{s}", None, 1))
    order = list(range(len(groups)))
    rng.shuffle(order)                            # split by WHOLE family, never inside one
    n = len(groups)
    split_of = {}
    for rank, gi in enumerate(order):
        split_of[gi] = "train" if rank < 0.7 * n else "val" if rank < 0.85 * n else "test"
    cases, cid = [], 0
    for gi, (fid, fam, k) in enumerate(groups):
        for _ in range(k):
            c = make_case(f"case{cid}", fid, rng, rs, T, fam)
            c["split"] = split_of[gi]
            cases.append(c)
            cid += 1
    return cases


ABDUCTION_ACTIONS = ["arrive", "threaten", "take", "drive"]     # our own assumption, said in the report


def make_abduction(n_families, n_single, seed, start_id, tax_path=None):
    """Extra cases for the new 'abduction' category. Separate random stream, so the
    original cases (and the M5 numbers) do not change. Split by whole family, 70/15/15."""
    rng, rs = random.Random(seed + 1000), np.random.RandomState(seed + 1000)
    T = load_tax(tax_path)
    groups = []
    for f in range(n_families + n_single):
        fam = {"category": "abduction", "actions": list(ABDUCTION_ACTIONS),
               "place": rng.choice(["station", "street", "car park", "school"]),
               "vehicle": rng.choice(["car", "car", "motorcycle"]), "hour": rng.choice([21, 23, 2, 18, 15])}
        groups.append((f"abd{f}" if f < n_families else f"abdsolo{f}", fam, 3 if f < n_families else 1))
    order = list(range(len(groups)))
    rng.shuffle(order)
    n = len(groups)
    split_of = {gi: ("train" if r < 0.7 * n else "val" if r < 0.85 * n else "test") for r, gi in enumerate(order)}
    cases, cid = [], start_id
    for gi, (fid, fam, k) in enumerate(groups):
        for _ in range(k):
            c = make_case(f"case{cid}", fid, rng, rs, T, fam)
            c["split"] = split_of[gi]
            cases.append(c)
            cid += 1
    return cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--n-families", type=int, default=60)
    ap.add_argument("--n-single", type=int, default=120)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--taxonomy", default="")
    ap.add_argument("--abduction-families", type=int, default=0)
    ap.add_argument("--abduction-single", type=int, default=0)
    a = ap.parse_args()
    cases = make_all(a.n_families, a.n_single, a.seed, a.taxonomy or None)
    if a.abduction_families or a.abduction_single:
        cases += make_abduction(a.abduction_families, a.abduction_single, a.seed, len(cases), a.taxonomy or None)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for c in cases:
            f.write(json.dumps(c) + "\n")
    by = {}
    for c in cases:
        by[c["split"]] = by.get(c["split"], 0) + 1
    nobs = sum(len(c["observations"]) for c in cases)
    print(f"{len(cases)} cases, {nobs} observations, splits {by} -> {a.out}")


if __name__ == "__main__":
    main()
