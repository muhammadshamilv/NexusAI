from rest_framework.exceptions import NotFound

from .models import Camera, Evidence


class EvidenceQueryService:
    @staticmethod
    def list_for_case(case_id) -> list[Evidence]:
        return list(Evidence.objects.filter(case_id=case_id).order_by("-created_at"))

    @staticmethod
    def get_in_case(case_id, evidence_id) -> Evidence:
        item = Evidence.objects.filter(id=evidence_id, case_id=case_id).first()
        if item is None:
            raise NotFound("Evidence not found.")
        return item

    @staticmethod
    def cameras_for_case(case_id) -> list[Camera]:
        return list(Camera.objects.filter(case_id=case_id).order_by("name"))
