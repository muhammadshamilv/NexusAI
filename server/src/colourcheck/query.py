import random
from collections import Counter

from observations.models import Observation
from observations.utils import load_taxonomy

from .models import ColourCheck, Verdict

PARTS = ("upper_colour", "lower_colour", "colour")


def checked_colours(case_id) -> dict:
    """What people have checked, as {observation_id: {part: {"value", "confidence", "checked"}}}.
    The newest answer for each colour wins. "Right" confirms the computer's reading, "wrong" replaces it
    with what the person chose, "can't tell" changes nothing. The computer's own reading is never
    overwritten in the database, only shown differently."""
    newest: dict = {}
    for row in ColourCheck.objects.filter(case_id=case_id, observation__isnull=False).order_by("-created_at"):
        newest.setdefault((str(row.observation_id), row.part), row)  # newest first, so the first one wins
    out: dict = {}
    for (oid, part), row in newest.items():
        if row.verdict == Verdict.UNCLEAR or not row.correct_value:
            continue
        out.setdefault(oid, {})[part] = {"value": row.correct_value, "confidence": 1.0, "checked": True}
    return out


def with_checks(attributes: dict, checks_for_observation: dict | None) -> dict:
    """The attributes as they should be used: the computer's reading, with people's checks on top."""
    return {**attributes, **checks_for_observation} if checks_for_observation else attributes


class ColourCheckQueryService:
    @staticmethod
    def next_item(case_id) -> dict | None:
        """One colour nobody has checked yet, picked at random so the sample is not all one video."""
        done = {(c.observation_id, c.part) for c in ColourCheck.objects.filter(case_id=case_id, observation__isnull=False)}
        rows = Observation.objects.filter(
            case_id=case_id, source__in=["video", "image"], evidence__status="ready", evidence__withdrawn_at__isnull=True,
        )
        todo = []
        for o in rows:
            for part in PARTS:
                value = (o.attributes.get(part) or {}).get("value")
                if value and value != "unknown" and (o.id, part) not in done:
                    todo.append((o, part, value))
        if not todo:
            return None
        o, part, value = random.choice(todo)
        return {"observation": o, "part": part, "value": value, "left": len(todo)}

    @staticmethod
    def summary(case_id) -> dict:
        rows = list(ColourCheck.objects.filter(case_id=case_id))
        # newest per observation+part counts (rows are newest first)
        seen, counted = set(), []
        for r in rows:
            key = (r.observation_id, r.part) if r.observation_id else (r.id,)
            if key in seen:
                continue
            seen.add(key)
            counted.append(r)
        judged = [r for r in counted if r.verdict != Verdict.UNCLEAR]

        def block(items):
            right = sum(1 for r in items if r.verdict == Verdict.RIGHT)
            return {"checked": len(items), "right": right, "wrong": len(items) - right}

        by_part = {p: block([r for r in judged if r.part == p]) for p in PARTS}
        by_read = {}
        for colour in load_taxonomy()["colours"]:
            items = [r for r in judged if r.read_value == colour]
            if items:
                by_read[colour] = block(items)
        mistakes = Counter((r.read_value, r.correct_value or "?") for r in judged if r.verdict == Verdict.WRONG)
        return {
            "all": block(judged),
            "unclear": len(counted) - len(judged),
            "by_part": by_part,
            "by_read_colour": by_read,
            "common_mistakes": [{"read": a, "really": b, "count": n} for (a, b), n in mistakes.most_common(5)],
        }
