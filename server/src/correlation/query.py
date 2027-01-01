from .models import Link


class LinkQueryService:
    @staticmethod
    def list_for_case(case_id) -> list[Link]:
        # Links that touch withdrawn evidence are not shown.
        rows = Link.objects.filter(case_id=case_id, evidence_a__withdrawn_at__isnull=True, evidence_b__withdrawn_at__isnull=True)
        rows = rows.prefetch_related("reviews__user")
        # Strong first, then Moderate, then Weak, then the hand-set score. (The trained ranker's score is only comparable between
        # candidates for the SAME statement, so the client uses it inside each statement's group, not here.)
        order = {"strong": 0, "moderate": 1, "weak": 2}
        return sorted(rows, key=lambda l: (order[l.strength], -l.score, l.created_at))

    @staticmethod
    def get_in_case(case_id, link_id) -> Link | None:
        return Link.objects.filter(id=link_id, case_id=case_id).prefetch_related("reviews__user").first()
