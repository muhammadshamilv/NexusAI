import uuid

import pytest
from django.utils import timezone

from activity.models import ActivityLog
from cases.models import Case, CaseMember

from conftest import CASE_BODY


def create_case(client, **changes):
    return client.post("/api/cases", {**CASE_BODY, **changes}, format="json")


def test_create_gives_a_reference_and_makes_the_creator_the_lead(lead):
    response = create_case(lead)
    assert response.status_code == 201
    year = timezone.localdate().year
    assert response.json()["reference"] == f"NX-{year}-0001"
    assert create_case(lead).json()["reference"] == f"NX-{year}-0002"
    member = CaseMember.objects.get(case__reference=f"NX-{year}-0001")
    assert member.is_lead and member.user.email == "lead@example.com"


def test_creating_a_case_is_written_to_the_activity_log(lead):
    case_id = create_case(lead).json()["id"]
    entry = ActivityLog.objects.get()
    assert entry.action == "case.created" and str(entry.case_id) == case_id
    assert "Jewellery" not in entry.sentence  # no case details in the log


def test_list_shows_only_my_cases(lead, other_lead):
    mine = create_case(lead).json()["id"]
    create_case(other_lead)
    ids = [c["id"] for c in lead.get("/api/cases").json()]
    assert ids == [mine]


def test_a_non_member_gets_not_found_from_every_case_endpoint(lead, other_lead):
    case_id = create_case(lead).json()["id"]
    url = f"/api/cases/{case_id}"
    for response in (other_lead.get(url), other_lead.patch(url, {"title": "x"}, format="json")):
        assert response.status_code == 404
        assert response.json()["detail"] == "Case not found."
    # a case that does not exist gives exactly the same answer
    assert other_lead.get(f"/api/cases/{uuid.uuid4()}").status_code == 404


def test_a_viewer_cannot_create_and_an_admin_cannot_list(viewer, admin):
    assert create_case(viewer).status_code == 403
    assert admin.get("/api/cases").status_code == 403
    assert create_case(admin).status_code == 403


def test_not_signed_in_is_refused(db):
    from rest_framework.test import APIClient

    assert APIClient().get("/api/cases").status_code == 403


def test_bad_input_gets_a_plain_refusal(lead):
    assert create_case(lead, category="not-a-category").status_code == 400
    assert create_case(lead, title="").status_code == 400
    assert create_case(lead, scene_latitude=99).status_code == 400
    ends_early = create_case(lead, incident_end="2026-01-02T20:00:00+05:30")
    assert ends_early.status_code == 400
    assert Case.objects.count() == 0


def test_closed_case_is_read_only_until_reopened(lead):
    case_id = create_case(lead).json()["id"]
    url = f"/api/cases/{case_id}"
    assert lead.patch(url, {"status": "closed"}, format="json").status_code == 200
    refused = lead.patch(url, {"title": "New title"}, format="json")
    assert refused.status_code == 409
    assert "closed" in refused.json()["detail"]
    assert lead.get(url).status_code == 200  # still readable
    assert lead.patch(url, {"status": "open"}, format="json").status_code == 200
    assert lead.patch(url, {"title": "New title"}, format="json").json()["title"] == "New title"
    actions = list(ActivityLog.objects.order_by("created_at").values_list("action", flat=True))
    assert actions == ["case.created", "case.closed", "case.reopened", "case.updated"]


def test_a_member_without_case_manage_cannot_edit(roles, lead):
    from conftest import make_user, signed_in_client

    case_id = create_case(lead).json()["id"]
    viewer_user = make_user("v2@example.com", "Viewer")
    CaseMember.objects.create(case_id=case_id, user=viewer_user)
    viewer = signed_in_client("v2@example.com")
    assert viewer.get(f"/api/cases/{case_id}").status_code == 200
    assert viewer.patch(f"/api/cases/{case_id}", {"title": "x"}, format="json").status_code == 403


def test_the_activity_log_cannot_be_changed(lead):
    create_case(lead)
    entry = ActivityLog.objects.get()
    entry.sentence = "changed"
    with pytest.raises(RuntimeError):
        entry.save()
    with pytest.raises(RuntimeError):
        entry.delete()


def test_an_archived_case_leaves_the_main_list_but_is_never_deleted(lead):
    case_id = create_case(lead).json()["id"]
    assert len(lead.get("/api/cases").json()) == 1
    archived = lead.post(f"/api/cases/{case_id}/archive")
    assert archived.status_code == 200
    assert lead.get("/api/cases").json() == []
    shown = lead.get("/api/cases?archived=1").json()
    assert len(shown) == 1 and shown[0]["archived"] is True
    assert Case.objects.count() == 1  # hidden, not deleted
    assert lead.get(f"/api/cases/{case_id}").status_code == 200  # still readable


def test_an_archived_case_cannot_be_changed_until_restored(lead):
    case_id = create_case(lead).json()["id"]
    lead.post(f"/api/cases/{case_id}/archive")
    refused = lead.patch(f"/api/cases/{case_id}", {"title": "New title"}, format="json")
    assert refused.status_code == 409 and "archived" in refused.json()["detail"]
    assert lead.post(f"/api/cases/{case_id}/restore").status_code == 200
    assert len(lead.get("/api/cases").json()) == 1
    assert lead.patch(f"/api/cases/{case_id}", {"title": "New title"}, format="json").json()["title"] == "New title"
    actions = list(ActivityLog.objects.order_by("created_at").values_list("action", flat=True))
    assert actions == ["case.created", "case.archived", "case.restored", "case.updated"]


def test_only_a_member_who_can_manage_may_archive(roles, lead, other_lead):
    from conftest import make_user, signed_in_client

    case_id = create_case(lead).json()["id"]
    assert other_lead.post(f"/api/cases/{case_id}/archive").status_code == 404  # not a member: not found
    viewer_user = make_user("v3@example.com", "Viewer")
    CaseMember.objects.create(case_id=case_id, user=viewer_user)
    viewer = signed_in_client("v3@example.com")
    assert viewer.post(f"/api/cases/{case_id}/archive").status_code == 403
    assert Case.objects.get(id=case_id).archived_at is None


def test_archiving_twice_changes_nothing_more(lead):
    case_id = create_case(lead).json()["id"]
    lead.post(f"/api/cases/{case_id}/archive")
    assert lead.post(f"/api/cases/{case_id}/archive").status_code == 200
    assert ActivityLog.objects.filter(action="case.archived").count() == 1


# ---- sharing a case with a team ----

def test_a_lead_adds_a_teammate_who_then_sees_the_case_and_the_list_shows_roles(lead, viewer):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    assert viewer.get(f"/api/cases/{case_id}").status_code == 404  # not a member yet
    added = lead.post(f"/api/cases/{case_id}/members", {"email": "viewer@example.com", "is_lead": False}, format="json")
    assert added.status_code == 201 and added.json()["role"] == "Viewer"
    assert viewer.get(f"/api/cases/{case_id}").status_code == 200  # now the same case is on their screen
    roles = {m["email"]: m["role"] for m in lead.get(f"/api/cases/{case_id}/members").json()}
    assert roles == {"lead@example.com": "Lead Investigator", "viewer@example.com": "Viewer"}


def test_a_viewer_can_see_the_team_but_not_change_it(lead, viewer):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    lead.post(f"/api/cases/{case_id}/members", {"email": "viewer@example.com", "is_lead": False}, format="json")
    assert viewer.get(f"/api/cases/{case_id}/members").status_code == 200
    assert viewer.post(f"/api/cases/{case_id}/members", {"email": "lead@example.com", "is_lead": False}, format="json").status_code == 403
