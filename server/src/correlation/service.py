from django.conf import settings
from django.db import transaction
from colourcheck.query import checked_colours, with_checks
from evidence.models import EvidenceStatus
from observations.models import Observation, ObservationSource
from registry.utils import is_intact

from .finder import MODEL_VERSION, find_links
from similarity.service import SimilarityService

from . import ranker as ranker_module
from .models import Link

TEXT_SOURCE = ObservationSource.TEXT


def _item(obs: Observation, checks: dict | None = None) -> dict:
    return {
        "id": str(obs.id), "evidence_id": str(obs.evidence_id), "evidence_title": obs.evidence.title,
        "source": obs.source, "object_class": obs.object_class,
        "attributes": with_checks(obs.attributes, (checks or {}).get(str(obs.id))),
        "starts_at": obs.starts_at, "ends_at": obs.ends_at, "confidence": obs.confidence,
        "is_negated": obs.is_negated, "is_uncertain": obs.is_uncertain,
        "text_start": obs.text_start, "text_end": obs.text_end, "children": [],
    }


def _describe(item: dict) -> str:
    """A short plain label for the camera side, like "Person · top blue · trousers black"."""
    a = item["attributes"]

    def value(name):
        found = a.get(name)
        return found.get("value") if isinstance(found, dict) else None

    parts = [item["object_class"].capitalize()]
    for name, word in (("upper_colour", "top"), ("lower_colour", "trousers"), ("colour", "colour")):
        v = value(name)
        if v and v not in ("unknown", "mixed"):
            parts.append(f"{word} {v}")
    direction = value("direction")
    if direction:
        parts.append(direction)
    return " · ".join(parts)


class CorrelationService:
    @staticmethod
    def refresh(case_id) -> int:
        """Work out the suggested links for a whole case, in one transaction. Safe to run any number of
        times. Links a person has already decided on are kept, never thrown away."""
        with transaction.atomic():
            rows = list(
                Observation.objects.select_related("evidence")
                .filter(case_id=case_id, evidence__withdrawn_at__isnull=True, evidence__status=EvidenceStatus.READY)
            )
            by_id = {str(o.id): o for o in rows}
            checks = checked_colours(case_id)  # colours a person has checked count above the computer's reading
            items = {str(o.id): _item(o, checks) for o in rows}
            for o in rows:  # attach bags to the person who carries them
                if o.parent_id and str(o.parent_id) in items:
                    items[str(o.parent_id)]["children"].append(items[str(o.id)])

            statements = [i for i in items.values() if i["source"] == TEXT_SOURCE and not i["is_negated"]]
            others = [i for i in items.values() if i["source"] != TEXT_SOURCE]
            use_ranker = settings.LINK_RANKER_FILE and is_intact("ranker", settings.LINK_RANKER_FILE)  # a changed file is not trusted
            ranker = ranker_module.load(settings.LINK_RANKER_FILE) if use_ranker else None
            suggestions = {(s["a"]["id"], s["b"]["id"]): s for s in find_links(statements, others, ranker)}

            existing = {}
            for link in Link.objects.filter(case_id=case_id).prefetch_related("reviews"):
                if link.observation_a_id is None or link.observation_b_id is None:
                    lost = True  # a side was replaced when its evidence was read again
                    key = None
                else:
                    lost = False
                    key = (str(link.observation_a_id), str(link.observation_b_id))
                    existing[key] = link
                if key in suggestions and not lost:
                    continue
                if link.reviews.all():  # decided on before: keep it, but ask for another look
                    if not link.needs_review:
                        link.needs_review = True
                        link.save(update_fields=["needs_review", "updated_at"])
                else:
                    link.delete()
                    existing.pop(key, None)

            for key, found in suggestions.items():
                a, b = by_id[key[0]], by_id[key[1]]
                fields = {
                    "score": found["score"], "strength": found["strength"], "values": found["values"],
                    "reasons": found["reasons"], "model_version": ranker.version if ranker else MODEL_VERSION, "needs_review": False,
                    "labels": {
                        "a": {"title": a.evidence.title, "kind": "statement",
                              "text": (a.evidence.text or "")[a.text_start:a.text_end] if a.text_start is not None else ""},
                        "b": {"title": b.evidence.title, "kind": b.source, "summary": _describe(found["b"]),
                              "starts_at": b.starts_at.isoformat() if b.starts_at else None,
                              "ends_at": b.ends_at.isoformat() if b.ends_at else None},
                    },
                }
                link = existing.get(key)
                if link is None:
                    Link.objects.create(
                        case_id=case_id, observation_a=a, observation_b=b,
                        evidence_a_id=a.evidence_id, evidence_b_id=b.evidence_id, **fields,
                    )
                else:
                    for name, value in fields.items():
                        setattr(link, name, value)
                    link.save()
            SimilarityService.rebuild(case_id)  # the case's fingerprint follows its confirmed and strong links
            return len(suggestions)
