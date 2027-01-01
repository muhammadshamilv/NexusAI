from django.db import transaction

from activity.mutation import ActivityMutationService

from . import catalog
from .models import ModelVersion
from .query import RegistryQueryService
from .utils import NeedsConfirmation

ENTITY = "model_version"
REPROCESS_SENTENCE = (
    "A new version of the picture-search model makes every saved picture vector useless for comparing, "
    "so all evidence has to be processed again. Confirm to go on."
)


class RegistryMutationService:
    @staticmethod
    def register_current(actor_id, confirm: bool = False) -> list[dict]:
        """Look at the files on this computer. A file that is new or changed becomes a new version and the active one.
        Nothing changes for a model whose file is the registered one. Returns what changed."""
        plan = []
        for e in catalog.entries():
            version, found = RegistryQueryService.current(e)
            active = ModelVersion.objects.filter(model=e["model"], active=True).first()
            if active and active.version == version and active.file_hash == found:
                continue
            plan.append((e, version, found, active))
        if not confirm and any(e["model"] in catalog.REPROCESS and active for e, _, _, active in plan):
            raise NeedsConfirmation(REPROCESS_SENTENCE)

        changes = []
        with transaction.atomic():
            for e, version, found, active in plan:
                ModelVersion.objects.filter(model=e["model"], active=True).update(active=False)
                row, _ = ModelVersion.objects.update_or_create(
                    model=e["model"], version=version,
                    defaults={"file": e["file"] if found else "", "file_hash": found, "scores": e["scores"], "card": e["card"], "active": True},
                )
                changes.append({"model": e["code"], "from": active.version if active else None, "to": row.version})
                ActivityMutationService.record(
                    actor_id, "model.registered", ENTITY, None, f"{e['code']} {e['name']}: registered {row.version}."
                )
            # Scores and cards of versions that stay active are kept up to date with the written results.
            for e in catalog.entries():
                ModelVersion.objects.filter(model=e["model"], active=True).update(scores=e["scores"], card=e["card"])
        return changes

    @staticmethod
    def activate(actor_id, version_id: int, confirm: bool = False) -> ModelVersion:
        """Make an older registered version the active one. It affects new processing only."""
        with transaction.atomic():
            target = ModelVersion.objects.select_for_update().get(id=version_id)
            if not target.active:
                if target.model in catalog.REPROCESS and not confirm:
                    raise NeedsConfirmation(REPROCESS_SENTENCE)
                ModelVersion.objects.filter(model=target.model, active=True).update(active=False)
                target.active = True
                target.save(update_fields=["active"])
                ActivityMutationService.record(
                    actor_id, "model.activated", ENTITY, None, f"{target.model}: made {target.version} the active version."
                )
        return target
