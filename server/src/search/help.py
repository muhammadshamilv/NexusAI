"""Help for someone who does not know what to type. Three lists made from what is already in the case:
words taken from the statements, a count of what the videos and pictures show, and things a witness
described that nothing shows. It only reads. It never changes anything and never names anyone."""
from collections import Counter

from colourcheck.query import checked_colours, with_checks
from evidence.models import EvidenceStatus
from observations.models import Observation, ObservationSource

UNKNOWN = {None, "", "unknown", "mixed"}
VEHICLES = {"car": "Cars", "motorcycle": "Motorbikes", "truck": "Trucks", "bus": "Buses", "bicycle": "Bicycles"}
BAGS = ("backpack", "handbag", "suitcase")
MOST_BUTTONS = 8


def _value(attributes: dict, name: str):
    found = attributes.get(name)
    return found.get("value") if isinstance(found, dict) else None


def _said_phrases(obs) -> list[dict]:
    """The search words for one said item, or nothing if it has no colour to search for."""
    a = obs.attributes
    if obs.object_class == "person":
        top, legs = _value(a, "upper_colour"), _value(a, "lower_colour")
        parts = ([f"a {top} top"] if top not in UNKNOWN else []) + ([f"{legs} trousers"] if legs not in UNKNOWN else [])
        return [{"query": "person in " + " and ".join(parts), "class": "person", "colours": [c for c in (top, legs) if c not in UNKNOWN]}] if parts else []
    colour = _value(a, "colour")
    if colour in UNKNOWN or (obs.object_class not in VEHICLES and obs.object_class not in BAGS):
        return []
    return [{"query": f"{colour} {obs.object_class}", "class": obs.object_class, "colours": [colour]}]


def _seen_colours(obs, checks) -> set:
    a = with_checks(obs.attributes, checks.get(str(obs.id)))
    return {c for c in (_value(a, "upper_colour"), _value(a, "lower_colour"), _value(a, "colour")) if c not in UNKNOWN}


class SearchHelpService:
    @staticmethod
    def for_case(case_id) -> dict:
        rows = Observation.objects.select_related("evidence").filter(case_id=case_id, evidence__withdrawn_at__isnull=True,
                                                                     evidence__status=EvidenceStatus.READY)
        said = [o for o in rows.filter(source=ObservationSource.TEXT, is_negated=False).order_by("created_at")]
        seen = list(rows.exclude(source=ObservationSource.TEXT))
        checks = checked_colours(case_id)  # a colour a person checked counts above the computer's reading

        buttons, not_seen = [], []
        for o in said:
            for p in _said_phrases(o):
                if p["query"] not in [b["query"] for b in buttons]:
                    buttons.append({"query": p["query"]})
                same_kind = [s for s in seen if s.object_class == p["class"]]
                # Only say "not seen" when the video could have shown it. A thing whose colour was unreadable might be it.
                could_be = any(not _seen_colours(s, checks) or _seen_colours(s, checks) & set(p["colours"]) for s in same_kind)
                if not could_be and p["query"] not in [n["query"] for n in not_seen]:
                    not_seen.append({"query": p["query"], "said_by": o.evidence.witness_label or o.evidence.title})

        groups: dict[str, Counter] = {}
        unreadable: Counter = Counter()
        for s in seen:
            a = with_checks(s.attributes, checks.get(str(s.id)))
            if s.object_class == "person":
                colour = _value(a, "upper_colour")
                name = "People"
            elif s.object_class in VEHICLES:
                colour, name = _value(a, "colour"), VEHICLES[s.object_class]
            elif s.object_class in BAGS:
                colour, name = _value(a, "colour"), "Bags"
            else:
                continue
            if colour in UNKNOWN:
                unreadable[name] += 1
            else:
                groups.setdefault(name, Counter())[(colour, s.object_class)] += 1

        summary = []
        for name in ("People", *VEHICLES.values(), "Bags"):
            if name not in groups and not unreadable[name]:
                continue
            items = []
            for (colour, cls), count in sorted(groups.get(name, {}).items(), key=lambda kv: (-kv[1], kv[0])):
                query = f"person in a {colour} top" if cls == "person" else f"{colour} {cls}"
                items.append({"label": f"{colour} top" if cls == "person" else colour, "count": count, "query": query})
            summary.append({"group": name, "items": items, "unreadable": unreadable[name]})

        return {"buttons": buttons[:MOST_BUTTONS], "summary": summary, "not_seen": not_seen}
