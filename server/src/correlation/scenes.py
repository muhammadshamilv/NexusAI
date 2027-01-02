"""Scenes: details from one statement that match the same moment of one video or picture.

A statement says "a person in a white shirt" and "a white car". The finder makes one link per detail and per
thing seen, so the Links tab shows many cards. A scene joins the links whose details agree on the same moment:
the person and the car are in the video within a few seconds of each other. Scenes go on top, single-detail links below.

A scene is a suggestion like any link. It never says what the people did, only that the described things are
seen together at about the same time. The things in a scene are NOT necessarily the same person or car:
`together` is the most details that sit on one box in the video, and the page shows it.
"""
from collections import defaultdict
from datetime import datetime, timedelta

WINDOW = timedelta(seconds=20)  # things that start within this long of each other share a moment
STRENGTH_RANK = {"strong": 0, "moderate": 1, "weak": 2}


def _time(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def _span(link) -> tuple[datetime | None, datetime | None]:
    b = (link.labels or {}).get("b") or {}
    start = _time(b.get("starts_at"))
    return start, _time(b.get("ends_at")) or start


def _best_for_each_detail(moment_links, accepted) -> list:
    """One link for each statement detail: the one a person accepted, else the strongest, else the highest score.
    A scene holds one choice per detail, so accepting the scene never accepts two different people for one detail."""
    best = {}
    for link in moment_links:
        key = (0 if link.id in accepted else 1, STRENGTH_RANK[link.strength], -link.score)
        if link.observation_a_id not in best or key < best[link.observation_a_id][0]:
            best[link.observation_a_id] = (key, link)
    return [link for _, link in best.values()]


def build_scenes(links, accepted=frozenset()) -> list[dict]:
    """Links in, scenes out. A scene needs at least two different statement details.
    `accepted` is the set of link ids a person already accepted."""
    pairs = defaultdict(list)  # one statement and one video or picture at a time
    for link in links:
        if link.observation_a_id is not None and link.observation_b_id is not None:
            pairs[(link.evidence_a_id, link.evidence_b_id)].append(link)

    scenes = []
    for (evidence_a, evidence_b), rows in pairs.items():
        # 1. Things seen: every link to the same person or car belongs to that thing.
        things = defaultdict(list)
        for link in rows:
            things[link.observation_b_id].append(link)
        seen = []  # (start, end, links)
        for thing_links in things.values():
            start, end = _span(thing_links[0])
            seen.append((start, end, thing_links))
        untimed = [s for s in seen if s[0] is None]
        timed = sorted((s for s in seen if s[0] is not None), key=lambda s: s[0])

        # 2. Moments: a thing that starts within WINDOW of the first thing of a moment is in that moment.
        moments = []  # each: {"first": start, "anchors": [...], "members": [...]}
        for thing in timed:
            if moments and thing[0] <= moments[-1]["first"] + WINDOW:
                moments[-1]["anchors"].append(thing)
            else:
                moments.append({"first": thing[0], "anchors": [thing]})
        # A thing seen for a long time (a parked car) also belongs to every moment it is visible in.
        for moment in moments:
            window_end = moment["first"] + WINDOW
            moment["members"] = list(moment["anchors"]) + [
                t for t in timed if t not in moment["anchors"] and t[1] >= moment["first"] and t[0] <= window_end
            ]
        if untimed:  # no time to compare: all of them count as one moment
            moments.append({"first": None, "anchors": untimed, "members": untimed})

        for moment in moments:
            candidates = [l for _, _, ls in moment["members"] for l in ls]
            chosen = _best_for_each_detail(candidates, accepted)
            if len(chosen) < 2:
                continue
            # The most details that land on ONE person or vehicle. Only these are on the same box in the video.
            on_one_thing = defaultdict(set)
            for link in chosen:
                on_one_thing[link.observation_b_id].add(link.observation_a_id)
            together = max(len(d) for d in on_one_thing.values())
            anchors = moment["anchors"]
            starts = [a[0] for a in anchors if a[0] is not None]
            ends = [a[1] for a in anchors if a[1] is not None]
            # Same thing together, then by detail and strength, so one person's lines sit side by side.
            order = {}
            for link in chosen:
                order.setdefault(link.observation_b_id, len(order))
            chosen.sort(key=lambda l: (order[l.observation_b_id], str(l.observation_a_id)))
            scenes.append({
                "id": f"{evidence_a}:{evidence_b}:{moment['first'].isoformat() if moment['first'] else 'untimed'}",
                "evidence_a_id": str(evidence_a),
                "evidence_b_id": str(evidence_b),
                "link_ids": [str(l.id) for l in chosen],
                "detail_count": len(chosen),
                "together": together,
                "thing_count": len(on_one_thing),
                "score": round(sum(l.score for l in chosen), 3),
                "starts_at": min(starts).isoformat() if starts else None,
                "ends_at": max(ends).isoformat() if ends else None,
            })

    # Two moments that end up with the same choices are one scene; a scene whose choices are all inside a bigger one is dropped.
    scenes.sort(key=lambda s: (s["starts_at"] or ""))
    kept = []
    for scene in scenes:
        mine = set(scene["link_ids"])
        if any(mine <= set(k["link_ids"]) for k in kept):
            continue
        kept = [k for k in kept if not set(k["link_ids"]) <= mine]
        kept.append(scene)
    scenes = kept

    # Details on the same person or car count most, then details in the same moment, then the score.
    scenes.sort(key=lambda s: (-s["together"], -s["detail_count"], -s["score"], s["starts_at"] or ""))
    return scenes
