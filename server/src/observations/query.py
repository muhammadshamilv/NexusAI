from .models import Observation


class ObservationQueryService:
    @staticmethod
    def list_for_case(case_id, evidence_id=None) -> list[Observation]:
        rows = Observation.objects.filter(case_id=case_id, evidence__withdrawn_at__isnull=True)
        if evidence_id:
            rows = rows.filter(evidence_id=evidence_id)
        return list(rows.order_by("evidence__created_at", "text_start", "created_at"))
