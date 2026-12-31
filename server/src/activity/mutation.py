from .models import ActivityLog


class ActivityMutationService:
    @staticmethod
    def record(actor_id, action: str, entity_type: str, entity_id, sentence: str, case_id=None) -> None:
        """Call this inside the same transaction as the change it describes."""
        ActivityLog.objects.create(
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            case_id=case_id,
            sentence=sentence[:300],
        )
