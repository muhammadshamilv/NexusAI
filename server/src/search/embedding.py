"""Numbers for people (when evidence is read) and for a search sentence (when searching).

Only the worker ever runs the model. The web server asks it and waits a few seconds; if there is no
answer, the search carries on with colours and kind alone, so search never breaks because of the model."""
import logging

from django.conf import settings
from django.db import transaction

from evidence.files import safe_absolute_path
from evidence.models import Evidence, EvidenceKind
from observations.crops import best_shot, cut_out
from observations.models import Observation
from processing import inference

from .models import PersonVector

logger = logging.getLogger(__name__)


def text_vector(text: str) -> list[float] | None:
    from .tasks import embed_sentence

    try:
        return embed_sentence.apply_async(args=[text], ignore_result=False).get(
            timeout=settings.SEARCH_SENTENCE_WAIT_SECONDS
        )
    except Exception:
        logger.warning("The picture model did not answer the search sentence", exc_info=True)
        return None


def index_people(evidence_id) -> int:
    """Store numbers for every person in one video or picture. Safe to run twice (it replaces)."""
    item = Evidence.objects.filter(id=evidence_id, withdrawn_at__isnull=True).first()
    if item is None or item.kind not in (EvidenceKind.VIDEO, EvidenceKind.IMAGE) or not item.file_path:
        return 0
    path = safe_absolute_path(item.file_path)
    crops, owners = [], []
    for person in Observation.objects.filter(evidence_id=item.id, object_class="person"):
        shot = best_shot(person.box or {})
        cut = cut_out(path, item.kind == EvidenceKind.VIDEO, shot[0], shot[1]) if shot else None
        if cut is not None:
            crops.append(cut[0])
            owners.append(person)
    vectors = inference.embed_people(crops) if crops else []
    with transaction.atomic():
        PersonVector.objects.filter(observation__evidence_id=item.id).delete()
        PersonVector.objects.bulk_create(
            PersonVector(observation=o, vector=v, model_version=settings.MODEL_VERSIONS["people_search"])
            for o, v in zip(owners, vectors)
        )
    return len(vectors)
