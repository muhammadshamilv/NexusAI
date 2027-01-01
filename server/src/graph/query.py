"""The graph of connections for one case.

It is a picture of records that already exist (evidence, what was seen or said, and the links), made fresh
on every request. Nothing is stored, so it can never disagree with the Links tab or the Timeline.
Lines: "read" = something the computer read from the evidence, "suggested" = a link nobody decided yet,
"confirmed" = a link a person accepted. A link a person rejected is not drawn."""
from django.utils import timezone

from correlation.query import LinkQueryService
from correlation.utils import to_link
from evidence.models import EvidenceStatus
from evidence.query import EvidenceQueryService
from observations.models import Observation

MAX_NODES = 150
VEHICLES = {"car", "motorcycle", "truck", "bus", "bicycle"}
BAGS = {"backpack", "handbag", "suitcase"}
STRENGTH = {"strong": 0, "moderate": 1, "weak": 2}


def _value(obs: Observation, name: str):
    found = (obs.attributes or {}).get(name)
    value = found.get("value") if isinstance(found, dict) else None
    return value if value and value not in ("unknown", "mixed") else None


def _describe(obs: Observation) -> str:
    parts = [obs.object_class.capitalize()]
    for name, word in (("upper_colour", "top"), ("lower_colour", "trousers"), ("colour", "colour")):
        if value := _value(obs, name):
            parts.append(f"{word} {value}")
    if obs.starts_at:
        parts.append(timezone.localtime(obs.starts_at).strftime("%H:%M"))
    return ", ".join(parts)


def _node_type(obs: Observation) -> str:
    if obs.source == "text":
        return "description"
    if obs.object_class in VEHICLES:
        return "vehicle"
    return "object" if obs.object_class in BAGS else "person"


class GraphQueryService:
    @staticmethod
    def for_case(case_id) -> dict:
        evidence = {
            e.id: e for e in EvidenceQueryService.list_for_case(case_id)
            if e.withdrawn_at is None and e.status == EvidenceStatus.READY
        }
        observations = list(
            Observation.objects.filter(case_id=case_id, evidence_id__in=list(evidence)).select_related("evidence__camera")
        )
        links = [to_link(l) for l in LinkQueryService.list_for_case(case_id)]
        links = [l for l in links if l["decision"] != "irrelevant"]

        nodes: dict[str, dict] = {}
        edges: list[dict] = []

        def node(key, type_, label, rank, **extra):
            if key not in nodes:
                nodes[key] = {"id": key, "type": type_, "label": label, "rank": rank, **extra}
            else:
                nodes[key]["rank"] = min(nodes[key]["rank"], rank)
            return key

        def edge(kind, source, target, state, evidence_id, **extra):
            edges.append({"id": f"{kind}:{source}>{target}", "kind": kind, "source": source, "target": target,
                          "state": state, "evidence_id": str(evidence_id), **extra})

        linked = {l["observation_a_id"] for l in links} | {l["observation_b_id"] for l in links}
        by_id = {str(o.id): o for o in observations}

        for o in observations:
            rank = 0 if str(o.id) in linked else 1
            ev = evidence[o.evidence_id]
            ev_key = node(f"e:{ev.id}", "evidence", ev.witness_label or ev.title, rank, kind=ev.kind, evidence_id=str(ev.id))
            if ev.camera_id and ev.camera:
                place = node(f"p:{ev.camera_id}", "place", ev.camera.name, rank)
                edge("near", ev_key, place, "read", ev.id)
            key = node(f"o:{o.id}", _node_type(o), _describe(o), rank, evidence_id=str(ev.id), observation_id=str(o.id))
            if o.source == "text":
                edge("described", ev_key, key, "read", ev.id)
                continue
            edge("seen_on", key, ev_key, "read", ev.id)
            if o.object_class == "person":
                for name, word in (("upper_colour", "top"), ("lower_colour", "trousers")):
                    if value := _value(o, name):
                        clothes = node(f"d:{name}:{value}", "description", f"{value} {word}", rank)
                        edge("wearing", key, clothes, "read", ev.id)
            holder = by_id.get(str(o.parent_id)) if o.parent_id else None
            if holder and o.object_class in BAGS:
                edge("carrying", f"o:{holder.id}", key, "read", ev.id)

        for l in links:
            a, b = l["observation_a_id"], l["observation_b_id"]
            if a and b and f"o:{a}" in nodes and f"o:{b}" in nodes:
                edge("supports", f"o:{a}", f"o:{b}", "confirmed" if l["decision"] == "relevant" else "suggested",
                     l["evidence_b_id"], link_id=l["id"], strength=l["strength"], needs_review=l["needs_review"],
                     reasons=[r.get("text", "") for r in l["reasons"]])

        # Many identical things (for example 40 cars seen at the same minute on one camera) become one box with a
        # count. Only things nobody linked are joined, so every linked item keeps its own box and its own lines.
        first: dict[tuple, str] = {}
        merged: dict[str, str] = {}
        for key, n in list(nodes.items()):
            if n["rank"] == 1 and key.startswith("o:"):
                same = (n["type"], n["label"], n["evidence_id"])
                if same in first:
                    merged[key] = first[same]
                    nodes[first[same]]["count"] = nodes[first[same]].get("count", 1) + 1
                    del nodes[key]
                else:
                    first[same] = key
        seen_edges: set[str] = set()  # the same line can be found many times (every item on one camera is "near" it): keep one
        joined = []
        for e in edges:
            e["source"], e["target"] = merged.get(e["source"], e["source"]), merged.get(e["target"], e["target"])
            e["id"] = f"{e['kind']}:{e['source']}>{e['target']}"
            if e["id"] not in seen_edges:
                seen_edges.add(e["id"])
                joined.append(e)
        edges = joined
        for n in nodes.values():
            if n.get("count", 1) > 1:
                n["label"] = f"{n['label']} ×{n['count']}"

        # Too many dots cannot be read: keep the ones that matter most (linked first) and say how many were left out.
        kept = sorted(nodes.values(), key=lambda n: (n["rank"], n["type"] != "evidence", n["label"]))[:MAX_NODES]
        keep = {n["id"] for n in kept}
        edges = [e for e in edges if e["source"] in keep and e["target"] in keep]
        return {
            "nodes": [{k: v for k, v in n.items() if k != "rank"} for n in kept],
            "edges": edges,
            "left_out": len(nodes) - len(kept),
        }
