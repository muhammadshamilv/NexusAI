from django.db.models.functions import Length
from rest_framework.exceptions import NotFound

from .models import Case, CaseMember
from .utils import number_from_reference

NOT_FOUND_SENTENCE = "Case not found."


class CaseQueryService:
    @staticmethod
    def list_for(user_id, archived: bool = False) -> list[Case]:
        # Cases a person may not see are left out here, in the query.
        cases = Case.objects.filter(members__user_id=user_id, archived_at__isnull=not archived)
        return list(cases.order_by("-created_at"))

    @staticmethod
    def get_for_member(case_id, user_id) -> Case:
        """A person who is not a member gets "not found", never "forbidden"."""
        case = Case.objects.filter(id=case_id, members__user_id=user_id).first()
        if case is None:
            raise NotFound(NOT_FOUND_SENTENCE)
        return case

    @staticmethod
    def last_number_in(year: int) -> int:
        latest = (
            Case.objects.filter(reference__startswith=f"NX-{year}-")
            .order_by(Length("reference").desc(), "-reference")
            .values_list("reference", flat=True)
            .first()
        )
        return number_from_reference(latest) if latest else 0

    @staticmethod
    def members_of(case_id) -> list[CaseMember]:
        return list(CaseMember.objects.filter(case_id=case_id).select_related("user", "user__role").order_by("created_at"))
