"""The Overview numbers for one case. It only reads, through the other modules' queries, and has no tables.
Every number is made here on the server, with the same rules as the tab it is shown beside."""
from collections import Counter

from cases.query import CaseQueryService
from correlation.query import LinkQueryService
from correlation.utils import to_link
from evidence.models import EvidenceKind, EvidenceStatus
from evidence.query import EvidenceQueryService
from observations.models import Observation

STRONGEST = 3
KIND_ORDER = [k.value for k in EvidenceKind]
STATUS_ORDER = [s.value for s in EvidenceStatus]


class DashboardQueryService:
    @staticmethod
    def for_case(case_id) -> dict:
        evidence = [e for e in EvidenceQueryService.list_for_case(case_id) if e.withdrawn_at is None]  # as the Evidence tab
        by_kind, by_status = Counter(e.kind for e in evidence), Counter(e.status for e in evidence)

        links = [to_link(l) for l in LinkQueryService.list_for_case(case_id)]  # as the Links tab
        waiting = [l for l in links if l["decision"] is None]
        accepted = [l for l in links if l["decision"] == "relevant"]
        rejected = [l for l in links if l["decision"] == "irrelevant"]
        strongest = [
            {
                "id": l["id"], "strength": l["strength"], "decision": l["decision"],
                "said": (l["labels"].get("a") or {}).get("text", ""), "seen": (l["labels"].get("b") or {}).get("summary", ""),
                "seen_title": (l["labels"].get("b") or {}).get("title", ""),
            }
            for l in links if l["decision"] != "irrelevant"
        ][:STRONGEST]  # the query already sorts strongest first

        ids = [e.id for e in evidence if e.status == EvidenceStatus.READY]
        seen = Observation.objects.filter(evidence_id__in=ids).exclude(source="text")
        tracks = seen.filter(source="video", starts_at__isnull=False, ends_at__isnull=False)  # the Timeline's bars
        people = Counter(seen.values_list("object_class", flat=True))
        return {
            "evidence": {
                "total": len(evidence),
                "by_kind": [{"kind": k, "count": by_kind[k]} for k in KIND_ORDER if by_kind[k]],
                "by_status": [{"status": s, "count": by_status[s]} for s in STATUS_ORDER if by_status[s]],
            },
            "links": {
                "possible": len(waiting) + len(accepted),  # the Links tab's "possible links" (rejected are hidden)
                "waiting": len(waiting), "accepted": len(accepted), "rejected": len(rejected),
                "strongest": strongest,
            },
            "seen": {
                "people": people["person"],
                "vehicles": sum(people[c] for c in ("car", "motorcycle", "truck", "bus", "bicycle")),
                "bags": sum(people[c] for c in ("backpack", "handbag", "suitcase")),
                "timeline_tracks": tracks.count(),
                "first_seen": tracks.order_by("starts_at").values_list("starts_at", flat=True).first(),
                "last_seen": tracks.order_by("-ends_at").values_list("ends_at", flat=True).first(),
            },
            "problems": [
                {"evidence_id": str(e.id), "title": e.title, "message": e.status_message}
                for e in evidence if e.status == EvidenceStatus.FAILED
            ],
        }

    @staticmethod
    def for_user(user_id) -> dict:
        """The same numbers for every open case this person is a member of. Each case row is the case's own
        dashboard, so a row can never disagree with that case's Overview."""
        rows = []
        for case in CaseQueryService.list_for(user_id):
            d = DashboardQueryService.for_case(case.id)
            rows.append({
                "id": str(case.id), "reference": case.reference, "title": case.title, "status": case.status,
                "evidence": d["evidence"]["total"], "waiting": d["links"]["waiting"],
                "accepted": d["links"]["accepted"], "failed": len(d["problems"]),
            })
        total = lambda key: sum(r[key] for r in rows)  # noqa: E731
        return {
            "cases": len(rows), "open": sum(1 for r in rows if r["status"] == "open"),
            "evidence": total("evidence"), "waiting": total("waiting"), "accepted": total("accepted"), "failed": total("failed"),
            "by_case": rows,
        }
