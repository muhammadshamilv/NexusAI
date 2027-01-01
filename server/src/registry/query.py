from observations.models import Observation

from . import catalog
from .models import ModelVersion
from .utils import file_state, hash_of


def version_text(entry: dict, found_hash: str) -> str:
    """The version as registered: the name, plus the first eight letters of the file's hash so a changed file is a new version."""
    if found_hash:
        return f"{entry['base']} {found_hash[:8]}"
    return entry.get("hand_set") or entry["base"]


def _row(v: ModelVersion) -> dict:
    return {
        "id": v.id, "version": v.version, "file": v.file, "hash": v.file_hash[:12], "scores": v.scores, "card": v.card,
        "active": v.active, "registered_at": v.registered_at,
    }


class RegistryQueryService:
    @staticmethod
    def list_models() -> dict:
        saved: dict[str, list[ModelVersion]] = {}
        for v in ModelVersion.objects.order_by("-registered_at"):
            saved.setdefault(v.model, []).append(v)
        models = []
        for e in catalog.entries():
            versions = saved.get(e["model"], [])
            active = next((v for v in versions if v.active), None)
            models.append({
                "model": e["model"], "code": e["code"], "name": e["name"], "job": e["job"],
                "state": file_state(e["model"], e["path"]),
                "needs_reprocess": e["model"] in catalog.REPROCESS,
                "active": _row(active) if active else None,
                "older": [_row(v) for v in versions if not v.active],
            })
        total = Observation.objects.count()
        return {
            "models": models,
            "trace": {"observations": total, "traced": total - Observation.objects.filter(run__model_versions={}).count()},
        }

    @staticmethod
    def run_versions() -> dict:
        """The active versions a new processing run records, so its observations can be traced to them."""
        return dict(
            ModelVersion.objects.filter(model__in=catalog.RUN_KEYS, active=True).values_list("model", "version")
        )

    @staticmethod
    def current(entry: dict) -> tuple[str, str]:
        found = hash_of(entry["path"])
        return version_text(entry, found), found
