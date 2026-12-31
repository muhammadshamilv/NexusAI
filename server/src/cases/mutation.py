from datetime import date

from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from activity.mutation import ActivityMutationService

from .models import Case, CaseMember, CaseStatus
from .query import CaseQueryService
from .utils import CASE_ENTITY, assert_case_open, format_reference

REFERENCE_LOCK_KEY = 70_001  # one number at a time, so two cases never get the same reference


class CaseMutationService:
    @staticmethod
    def create(actor_id, data: dict, today: date | None = None) -> Case:
        today = today or timezone.localdate()  # the business time zone, not the browser's
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(%s)", [REFERENCE_LOCK_KEY])
            number = CaseQueryService.last_number_in(today.year) + 1
            case = Case.objects.create(reference=format_reference(today.year, number), **data)
            # Whoever creates a case becomes its lead, so a case always has a lead.
            CaseMember.objects.create(case=case, user_id=actor_id, is_lead=True)
            ActivityMutationService.record(
                actor_id, "case.created", CASE_ENTITY, case.id,
                f"Created case {case.reference}", case_id=case.id,
            )
        return case

    @staticmethod
    def update(actor_id, case_id, data: dict) -> Case:
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            reopening = case.status == CaseStatus.CLOSED and data == {"status": CaseStatus.OPEN}
            if not reopening:
                assert_case_open(case)  # a closed case can be read but not changed

            for field, value in data.items():
                setattr(case, field, value)
            if case.incident_end and case.incident_end < case.incident_start:
                raise ValidationError({"detail": "The incident cannot end before it starts."})
            case.save()

            if reopening:
                action, sentence = "case.reopened", f"Reopened case {case.reference}"
            elif data.get("status") == CaseStatus.CLOSED:
                action, sentence = "case.closed", f"Closed case {case.reference}"
            else:
                action, sentence = "case.updated", f"Edited case {case.reference}"
            ActivityMutationService.record(
                actor_id, action, CASE_ENTITY, case.id, sentence, case_id=case.id
            )
        return case
