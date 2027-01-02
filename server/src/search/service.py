from django.db import transaction
from rest_framework.exceptions import NotFound

from activity.mutation import ActivityMutationService
from cases.utils import CASE_ENTITY
from colourcheck.query import checked_colours
from correlation.finder import MODEL_VERSION, compare
from correlation.scenes import WINDOW
from correlation.service import _describe, _item
from evidence.models import EvidenceStatus
from observations.models import Observation, ObservationSource
from observations.utils import load_taxonomy

from . import embedding
from .models import PersonVector, Search, SearchFeedback
from .parser import parse_query

MAX_RESULTS = 20
MAX_COMBINED = 10
RANK = {"strong": 0, "moderate": 1, "weak": 2}
LOOKS_TOP = 10  # a person in the picture model's top 10 gets a "looks like your words" reason
LOOKS_ADD = 5  # and the top 5 are shown even when the colours could not be compared
LOOKS_BONUS = 0.25  # how much a good look can lift a result inside its strength group
COLOUR_WORDS = {"upper_colour": "Top colour", "lower_colour": "Trousers colour", "colour": "Colour"}
CLOTHING_NOTE = "clothing types like hoodie or jacket"


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _looks(case_id, kind, text):
    """How well each person's picture fits the words: {observation_id: rank} (0 is best), and how many people
    were ranked. Returns (None, 0, note) when the model could not be used."""
    vectors = {
        str(v.observation_id): v.vector
        for v in PersonVector.objects.filter(observation__case_id=case_id, observation__evidence__withdrawn_at__isnull=True,
                                             observation__evidence__status=EvidenceStatus.READY)
        .select_related("observation__evidence") if kind not in ("video", "image") or v.observation.evidence.kind == kind
    }
    if not vectors:
        return None, 0, None
    sentence = embedding.text_vector(text)
    if sentence is None:
        return None, 0, "The picture model did not answer in time, so this search used colours and kind only."
    order = sorted(vectors, key=lambda k: -_dot(sentence, vectors[k]))
    return {k: r for r, k in enumerate(order)}, len(order), None


def _knows_any(other, wanted) -> bool:
    """True if the computer read any of the colours the search asks about (even a different one)."""
    for name in wanted:
        found = other["attributes"].get(name)
        value = found.get("value") if isinstance(found, dict) else None
        if value and value not in ("unknown", "mixed"):
            return True
    return False


def _row(other, strength, score, reasons):
    return {
        "observation_id": other["id"], "evidence_id": other["evidence_id"],
        "evidence": {"id": other["evidence_id"], "title": other["evidence_title"], "kind": other["source"]},
        "starts_at": other["starts_at"], "ends_at": other["ends_at"],
        "summary": _describe(other), "strength": strength, "score": score, "reasons": reasons,
    }


def _candidates(case_id, kind: str | None) -> list[dict]:
    rows = list(
        Observation.objects.select_related("evidence").filter(
            case_id=case_id, evidence__withdrawn_at__isnull=True, evidence__status=EvidenceStatus.READY,
        ).exclude(source=ObservationSource.TEXT)
    )
    checks = checked_colours(case_id)  # a colour a person checked counts above the computer's reading
    items = {str(o.id): _item(o, checks) for o in rows}
    for o in rows:
        if o.parent_id and str(o.parent_id) in items:
            items[str(o.parent_id)]["children"].append(items[str(o.id)])
    if kind in ("video", "image"):
        items = {k: v for k, v in items.items() if v["source"] == kind}
    return list(items.values())


def _look_reason(rank, total, only=False):
    text = (
        f"By how the person looks, the computer guesses this is close to your words (number {rank + 1} of {total} people). "
        "The colours could not be compared, so this is only a guess from the picture."
        if only else
        f"How the person looks also fits your words (number {rank + 1} of {total} people, a guess from the picture)."
    )
    return {"code": "looks_like", "kind": "support", "supports": True, "weight": 0.0, "text": text}


def _with_look(row, looks, total):
    rank = looks.get(str(row["observation_id"]))
    if rank is None:
        return row
    row["score"] += LOOKS_BONUS * (1 - rank / total)
    if rank < LOOKS_TOP:
        row["reasons"] = [*row["reasons"], _look_reason(rank, total)]
    return row


def _near(a, b) -> bool:
    """Two results are at the same moment: the same video or picture, and within WINDOW seconds of each other.
    A picture has one moment, so two results in the same picture always are."""
    if a["evidence_id"] != b["evidence_id"]:
        return False
    if a["evidence"]["kind"] == "image":
        return True
    if a["starts_at"] is None or b["starts_at"] is None:
        return False
    return a["starts_at"] <= b["ends_at"] + WINDOW and b["starts_at"] <= a["ends_at"] + WINDOW


def _combine(main_rows, companion_rows) -> list[dict]:
    """Pair each result for the first thing with a result for the second thing at the same moment. Best pairs first,
    and a result is used in one pair only, so the leftovers stay as single results below."""
    pairs = []
    for a in main_rows:
        for b in companion_rows:
            if _near(a, b):
                weakest = max((a["strength"], b["strength"]), key=RANK.get)
                pairs.append({"strength": weakest, "score": round(a["score"] + b["score"], 3), "parts": [a, b]})
    pairs.sort(key=lambda p: (RANK[p["strength"]], -p["score"]))
    used, out = set(), []
    for pair in pairs:
        ids = {p["observation_id"] for p in pair["parts"]}
        if ids & used:
            continue
        used |= ids
        first = min((p for p in pair["parts"] if p["starts_at"]), key=lambda p: p["starts_at"], default=None)
        last = max((p for p in pair["parts"] if p["ends_at"]), key=lambda p: p["ends_at"], default=None)
        pair["evidence"] = pair["parts"][0]["evidence"]
        pair["evidence_id"] = pair["parts"][0]["evidence_id"]
        pair["starts_at"] = first["starts_at"] if first else None
        pair["ends_at"] = last["ends_at"] if last else None
        out.append(pair)
    return out[:MAX_COMBINED]


class FeedbackService:
    @staticmethod
    def give(actor_id, case, search_id, observation_id, decision, note) -> dict:
        search = Search.objects.filter(id=search_id, case_id=case.id).first()
        shown = next((r for r in (search.results if search else []) if r["observation_id"] == str(observation_id)), None)
        if shown is None:
            raise NotFound("That result was not in this search.")
        with transaction.atomic():
            row = SearchFeedback.objects.create(
                search=search, observation_id=observation_id, user_id=actor_id, decision=decision, note=note.strip(),
                values={**shown, "understood": search.understood}, model_version=search.model_version,
            )
            # The log says that feedback was given, never about what.
            ActivityMutationService.record(actor_id, "search.feedback", CASE_ENTITY, case.id,
                                           f"Gave feedback on a search result in case {case.reference}", case_id=case.id)
        return {"id": str(row.id), "decision": row.decision, "note": row.note, "created_at": row.created_at}


    @staticmethod
    def kept(case_id) -> list[dict]:
        """The search results a person accepted. For each result only the newest decision counts, so a result that
        was accepted and later rejected is not kept. It reads feedback that is already stored and never edits it.
        A search stores only codes for its reasons, so the reasons are written again from the search words and the
        evidence as it is now (with any colour a person checked)."""
        newest: dict = {}
        rows = SearchFeedback.objects.filter(search__case_id=case_id, observation__isnull=False).select_related("search", "user", "observation__evidence")
        for row in rows.order_by("-created_at"):
            newest.setdefault(row.observation_id, row)
        checks = checked_colours(case_id)
        out = []
        for row in newest.values():
            obs = row.observation
            if row.decision != "relevant" or obs.evidence.withdrawn_at is not None:
                continue
            item = _item(obs, checks)
            reasons = []
            said = row.search.understood
            companion = said.get("companion") or {}
            # A search for a person and a car has words for each: use the words for this kind of thing.
            mine = companion if obs.object_class in (companion.get("classes") or []) else said
            for name, word in COLOUR_WORDS.items():
                wanted = (mine.get("attributes") or {}).get(name)
                found = item["attributes"].get(name)
                seen = found.get("value") if isinstance(found, dict) else None
                if not wanted or seen in (None, "", "unknown", "mixed"):
                    continue
                ok = wanted == seen
                reasons.append({"kind": "support" if ok else "conflict", "supports": ok,
                                "text": f"{word}: your search says {wanted}, and the {obs.source} shows {seen}"})
            out.append({
                "id": str(row.id), "observation_id": str(obs.id), "query": row.search.query,
                "summary": _describe(item), "evidence": {"title": obs.evidence.title, "kind": obs.source},
                "starts_at": obs.starts_at, "ends_at": obs.ends_at, "strength": row.values.get("strength", "weak"),
                "reasons": reasons, "decided_by": row.user.name, "decided_at": row.created_at, "note": row.note,
            })
        return sorted(out, key=lambda r: (r["starts_at"] is None, r["starts_at"]))


class SearchService:
    @staticmethod
    def run(actor_id, case, text: str, kind: str | None = None) -> dict:
        parsed = parse_query(text, load_taxonomy())
        if "error" in parsed:
            return {"understood": None, "unread": [], "notice": None, "results": [], "combined": [], "message": parsed["error"], "search_id": None}

        others = _candidates(case.id, kind)
        parts = [{"classes": parsed["classes"], "attributes": parsed["attributes"]}]
        if parsed.get("companion"):
            parts.append(parsed["companion"])
        looks, looked_at, notice = (None, 0, None)
        if "person" in parsed["classes"]:
            looks, looked_at, notice = _looks(case.id, kind, text)
        part_rows = []  # what each part of the sentence found, best first
        for part in parts:
            found, not_compared = [], []
            for object_class in part["classes"]:
                probe = {
                    "id": "search", "object_class": object_class, "attributes": {k: {"value": v} for k, v in part["attributes"].items()},
                    "starts_at": None, "ends_at": None, "is_negated": False, "is_uncertain": False,
                    "text_start": None, "text_end": None, "confidence": 1.0,
                }
                for other in others:
                    result = compare(probe, other, voice="your search")
                    if result is None:
                        if object_class == "person" and not _knows_any(other, part["attributes"]):
                            not_compared.append(other)  # colours unreadable: the look may still help
                        continue  # (a person whose colours were read and clash is never brought back)
                    if result["strength"] == "weak":
                        continue  # a search shows only real matches: a clash is not a result
                    reasons = [r for r in result["reasons"] if r["code"] != "time_unknown"]
                    found.append(_row(other, result["strength"], result["score"], reasons))
            if looks is not None and "person" in part["classes"]:
                found = [_with_look(r, looks, looked_at) for r in found]
                for other in not_compared:
                    rank = looks.get(str(other["id"]))
                    if rank is not None and rank < LOOKS_ADD:
                        found.append(_row(other, "weak", LOOKS_BONUS * (1 - rank / looked_at), [_look_reason(rank, looked_at, only=True)]))
            found.sort(key=lambda r: (RANK[r["strength"]], -r["score"]))
            part_rows.append(found)
        # Things found together at the same moment come first. Everything not used in such a pair stays as a single result.
        combined = _combine(part_rows[0], part_rows[1]) if len(part_rows) > 1 else []
        in_pair = {p["observation_id"] for c in combined for p in c["parts"]}
        singles = [r for rows in part_rows for r in rows if r["observation_id"] not in in_pair]
        singles.sort(key=lambda r: (RANK[r["strength"]], -r["score"]))
        results = singles[:MAX_RESULTS]
        shown = [p for c in combined for p in c["parts"]] + results
        unread = parsed["unread"]
        if looks is not None:
            unread = [n for n in unread if not n.startswith(CLOTHING_NOTE)]
            notice = "Your words were also compared with how each person looks. That part is only a guess."
        record = Search.objects.create(
            case=case, user_id=actor_id, query=text[:300],
            understood={"classes": parsed["classes"], "attributes": parsed["attributes"], "companion": parsed.get("companion")},
            result_count=len(shown), model_version=MODEL_VERSION,
            results=[{"observation_id": r["observation_id"], "strength": r["strength"], "score": round(r["score"], 3),
                      "reason_codes": [x["code"] for x in r["reasons"]]} for r in shown],
        )
        # The log says a search happened, never what was typed or found.
        ActivityMutationService.record(actor_id, "evidence.searched", CASE_ENTITY, case.id,
                                       f"Searched the evidence in case {case.reference}", case_id=case.id)
        return {
            "understood": parsed["understood"], "unread": unread, "notice": notice, "results": results, "combined": combined,
            "message": None if shown else "No good match. Nothing in this case fits those words well enough to show.",
            "search_id": str(record.id), "model_version": MODEL_VERSION,
        }
