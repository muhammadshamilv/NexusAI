import json
from functools import lru_cache

from django.conf import settings

from .models import Observation


@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    """The one list of names. Colours, classes and synonyms are never typed anywhere else."""
    with open(settings.TAXONOMY_FILE, encoding="utf-8") as file:
        return json.load(file)


def to_observation(item: Observation) -> dict:
    return {
        "id": str(item.id),
        "evidence_id": str(item.evidence_id),
        "source": item.source,
        "object_class": item.object_class,
        "attributes": item.attributes,
        "confidence": item.confidence,
        "box": item.box,
        "text_start": item.text_start,
        "text_end": item.text_end,
        "is_negated": item.is_negated,
        "is_uncertain": item.is_uncertain,
        "parent_id": str(item.parent_id) if item.parent_id else None,
        "starts_at": item.starts_at,
        "ends_at": item.ends_at,
    }
