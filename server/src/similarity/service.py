"""Builds a case's fingerprint from what people have confirmed, and nothing else."""
from collections import Counter

from django.utils import timezone

from cases.models import Case
from correlation.models import Link
from correlation.utils import current_review

from .models import CaseFingerprint

VERSION = "fingerprint-1"
VEHICLES = {"car", "motorcycle", "truck", "bus", "bicycle"}
UNKNOWN = {None, "", "unknown", "mixed", "none"}
# Words in the scene name that tell the type of place. Only the type is kept, never the name itself.
PLACES = {
    "shop": ("shop", "store", "jewel", "market", "mall", "showroom", "pharmacy", "bakery", "bank", "atm"),
    "school": ("school", "college", "university", "campus"),
    "station": ("station", "airport", "terminal", "bus stand"),
    "car park": ("parking", "car park"),
    "street": ("road", "street", "lane", "highway", "junction", "bridge", "chowk"),
}


def part_of_day(moment) -> str:
    hour = timezone.localtime(moment).hour
    return "night" if hour >= 21 or hour < 5 else "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"


def place_type(scene_name: str) -> str | None:
    name = (scene_name or "").lower()
    for kind, words in PLACES.items():
        if any(word in name for word in words):
            return kind
    return None


def _value(obs, name):
    found = (obs.attributes or {}).get(name)
    value = found.get("value") if isinstance(found, dict) else None
    return None if value in UNKNOWN else value


class SimilarityService:
    @staticmethod
    def build(case: Case, links=None) -> dict:
        """The fingerprint from confirmed links and strong suggestions. A link a person rejected is never used."""
        if links is None:
            links = Link.objects.filter(case=case).select_related("observation_a").prefetch_related("reviews")
        clothing, vehicles = set(), Counter()
        for link in links:
            review = current_review(link)
            decision = review.decision if review else None
            if decision == "irrelevant" or not (decision == "relevant" or (decision is None and link.strength == "strong")):
                continue
            said = link.observation_a
            if said is None:
                continue
            if said.object_class == "person":
                for name in ("upper_colour", "lower_colour", "carried_colour"):
                    if (value := _value(said, name)):
                        clothing.add(f"{name}={value}")
            elif said.object_class in VEHICLES:
                vehicles[(said.object_class, _value(said, "colour"))] += 1
        vehicle_type, vehicle_colour = vehicles.most_common(1)[0][0] if vehicles else (None, None)
        return {
            "clothing": sorted(clothing), "actions": [], "category": case.category,
            "vehicle_type": vehicle_type, "vehicle_colour": vehicle_colour,
            "part_of_day": part_of_day(case.incident_start), "place_type": place_type(case.scene_name),
        }

    @staticmethod
    def rebuild(case_id) -> CaseFingerprint:
        case = Case.objects.get(id=case_id)
        row, _ = CaseFingerprint.objects.update_or_create(
            case=case, defaults={"features": SimilarityService.build(case), "version": VERSION}
        )
        return row
