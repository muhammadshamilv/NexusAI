from datetime import date

from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from accounts.models import User

from activity.mutation import ActivityMutationService

from .models import Case, CaseMember, CaseStatus
from .query import CaseQueryService
from .utils import CASE_ENTITY, LastLead, assert_case_open, format_reference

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

    @staticmethod
    def archive(actor_id, case_id) -> Case:
        """Hide a case from the main list. The case, its evidence and its history all stay."""
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            if case.archived_at is None:
                case.archived_at = timezone.now()
                case.save(update_fields=["archived_at", "updated_at"])
                ActivityMutationService.record(
                    actor_id, "case.archived", CASE_ENTITY, case.id,
                    f"Archived case {case.reference}", case_id=case.id,
                )
        return case

    @staticmethod
    def restore(actor_id, case_id) -> Case:
        with transaction.atomic():
            case = Case.objects.select_for_update().get(id=case_id)
            if case.archived_at is not None:
                case.archived_at = None
                case.save(update_fields=["archived_at", "updated_at"])
                ActivityMutationService.record(
                    actor_id, "case.restored", CASE_ENTITY, case.id,
                    f"Restored case {case.reference}", case_id=case.id,
                )
        return case

    @staticmethod
    def add_member(actor_id, case: Case, email: str, is_lead: bool) -> CaseMember:
        with transaction.atomic():
            locked = Case.objects.select_for_update().get(id=case.id)
            assert_case_open(locked)
            user = User.objects.filter(email=email.strip().lower(), status="active").first()
            if user is None:
                raise NotFound("No active account with that email.")
            if CaseMember.objects.filter(case_id=case.id, user=user).exists():
                raise ValidationError({"detail": "That person is already in this case."})
            member = CaseMember.objects.create(case_id=case.id, user=user, is_lead=is_lead)
            ActivityMutationService.record(
                actor_id, "case.member_added", CASE_ENTITY, case.id,
                f"Added a member to case {case.reference}", case_id=case.id,
            )
        return member

    @staticmethod
    def remove_member(actor_id, case: Case, user_id) -> None:
        with transaction.atomic():
            locked = Case.objects.select_for_update().get(id=case.id)
            assert_case_open(locked)
            member = CaseMember.objects.filter(case_id=case.id, user_id=user_id).first()
            if member is None:
                raise NotFound("That person is not in this case.")
            leads = CaseMember.objects.filter(case_id=case.id, is_lead=True).count()
            if member.is_lead and leads <= 1:
                raise LastLead()
            member.delete()
            ActivityMutationService.record(
                actor_id, "case.member_removed", CASE_ENTITY, case.id,
                f"Removed a member from case {case.reference}", case_id=case.id,
            )
