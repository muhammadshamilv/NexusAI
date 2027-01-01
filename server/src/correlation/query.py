from django.db.models import Case, IntegerField, Value, When

from .models import Link


class LinkQueryService:
    @staticmethod
    def list_for_case(case_id) -> list[Link]:
        rank = Case(
            When(strength="strong", then=Value(0)), When(strength="moderate", then=Value(1)),
            default=Value(2), output_field=IntegerField(),
        )
        # Links that touch withdrawn evidence are not shown.
        rows = (
            Link.objects.filter(case_id=case_id, evidence_a__withdrawn_at__isnull=True, evidence_b__withdrawn_at__isnull=True)
            .prefetch_related("reviews__user")
            .annotate(rank=rank)
            .order_by("rank", "-score", "created_at")
        )
        return list(rows)

    @staticmethod
    def get_in_case(case_id, link_id) -> Link | None:
        return Link.objects.filter(id=link_id, case_id=case_id).prefetch_related("reviews__user").first()
