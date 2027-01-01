"""The closest other cases to one case. The scoring reads only the `case_fingerprints` table: nothing else can leak."""
from collections import Counter

from django.conf import settings

from cases.models import Case, CaseMember
from registry.utils import is_intact

from .models import CaseFingerprint
from .score import NAMES, load_weights, points, similarities
from .service import SimilarityService

SHOWN = 5
MIN_SCORE = 20  # below this two cases have little in common, and the list would only be noise
RARE = 3        # a value found in fewer cases than this could point to one case, so it is never shown
PART_NAME = {"clothing": "Clothes", "actions": "Actions", "category": "Kind of crime", "vehicle": "Vehicle", "setting": "Time and place"}
CLOTHES_WORD = {"upper_colour": "top", "lower_colour": "trousers", "carried_colour": "bag"}


def _items(f: dict) -> dict[str, str]:
    """Every detail of a fingerprint that could be shared, as {key: words shown to people}."""
    items = {}
    for entry in f.get("clothing", []):
        name, _, colour = entry.partition("=")
        items[f"clothing={entry}"] = f"{colour} {CLOTHES_WORD.get(name, name)}"
    if f.get("vehicle_type"):
        items[f"vehicle_type={f['vehicle_type']}"] = f["vehicle_type"]
        if f.get("vehicle_colour"):
            items[f"vehicle={f['vehicle_colour']} {f['vehicle_type']}"] = f"{f['vehicle_colour']} {f['vehicle_type']}"
    for key in ("category", "part_of_day", "place_type"):
        if f.get(key):
            items[f"{key}={f[key]}"] = f[key].replace("_", " ")
    return items


class SimilarityQueryService:
    @staticmethod
    def for_case(case_id, user_id) -> dict:
        mine = SimilarityService.rebuild(case_id).features
        others = list(CaseFingerprint.objects.exclude(case_id=case_id).values_list("case_id", "features"))
        weights, version = load_weights(settings.SIMILARITY_WEIGHTS_FILE if is_intact("similarity", settings.SIMILARITY_WEIGHTS_FILE) else "")  # a changed file is not trusted

        seen_in = Counter(key for f in [mine, *[f for _, f in others]] for key in _items(f))  # in how many cases each detail appears
        my_items = _items(mine)

        scored = []
        for other_id, features in others:
            score, each = points(similarities(mine, features), weights)
            if score < MIN_SCORE:
                continue
            theirs = _items(features)
            shared = [my_items[k] for k in my_items if k in theirs and seen_in[k] >= RARE]
            parts = [{"name": PART_NAME[n], "points": round(p)} for n, p in zip(NAMES, each) if round(p) > 0]
            scored.append((score, other_id, shared, parts))
        scored.sort(key=lambda row: -row[0])
        top = scored[:SHOWN]

        ids = [row[1] for row in top]
        member_of = set(CaseMember.objects.filter(user_id=user_id, case_id__in=ids).values_list("case_id", flat=True))
        titles = {c.id: c for c in Case.objects.filter(id__in=member_of)}
        leads = {}
        for m in CaseMember.objects.filter(case_id__in=set(ids) - member_of, is_lead=True).select_related("user"):
            leads.setdefault(m.case_id, []).append({"name": m.user.name, "email": m.user.email})

        cases = []
        for score, other_id, shared, parts in top:
            row = {"id": str(other_id), "score": round(score), "shared": shared, "parts": parts, "member": other_id in member_of}
            if other_id in member_of:
                row.update(reference=titles[other_id].reference, title=titles[other_id].title)
            else:
                row["lead"] = leads.get(other_id, [])
            cases.append(row)
        return {"cases": cases, "others": len(others), "model_version": version,
                "label": "Behaviour similarity, not a probability"}
