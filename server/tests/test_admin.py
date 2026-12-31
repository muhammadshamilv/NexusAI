import pytest

from accounts.models import Role, User
from activity.models import ActivityLog

from conftest import CASE_BODY, PASSWORD, make_user, signed_in_client

NEW_PASSWORD = "another-long-password"


def role_id(name):
    return str(Role.objects.get(name=name).id)


def new_user_body(email="new@example.com", role="Investigator", password="starter-password-1"):
    return {"email": email, "name": "New Person", "role_id": role_id(role), "password": password}


# ---- change own password -------------------------------------------------------------------

def test_changing_the_password_keeps_this_device_and_signs_out_the_others(lead):
    other_device = signed_in_client("lead@example.com")
    response = lead.post(
        "/api/auth/change-password", {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json"
    )
    assert response.status_code == 204
    assert lead.get("/api/auth/me").status_code == 200  # this device stays
    assert other_device.get("/api/auth/me").status_code in (401, 403)  # the other one must sign in again
    assert User.objects.get(email="lead@example.com").check_password(NEW_PASSWORD)
    assert ActivityLog.objects.filter(action="user.password_changed").exists()


def test_the_current_password_must_be_right_and_the_new_one_long_enough(lead):
    wrong = lead.post(
        "/api/auth/change-password", {"current_password": "nope-nope-nope", "new_password": NEW_PASSWORD}, format="json"
    )
    assert wrong.status_code == 400 and "current password is wrong" in wrong.json()["detail"]
    short = lead.post("/api/auth/change-password", {"current_password": PASSWORD, "new_password": "short"}, format="json")
    assert short.status_code == 400
    assert User.objects.get(email="lead@example.com").check_password(PASSWORD)


def test_the_log_never_holds_a_password(lead):
    lead.post("/api/auth/change-password", {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json")
    assert not ActivityLog.objects.filter(sentence__icontains=NEW_PASSWORD).exists()


# ---- users and roles (admin) ---------------------------------------------------------------

@pytest.fixture
def admin_client(admin):
    return admin  # the fixture is already a signed-in client


def test_an_admin_creates_a_user_who_can_then_sign_in(admin_client):
    response = admin_client.post("/api/users", new_user_body(), format="json")
    assert response.status_code == 201
    assert "password" not in response.json()
    user = User.objects.get(email="new@example.com")
    assert user.check_password("starter-password-1") and user.role.name == "Investigator"
    assert not ActivityLog.objects.filter(sentence__icontains="starter-password").exists()


def test_a_duplicate_email_and_a_weak_password_are_refused(admin_client):
    admin_client.post("/api/users", new_user_body(), format="json")
    assert admin_client.post("/api/users", new_user_body(email="NEW@example.com"), format="json").status_code == 409
    assert admin_client.post("/api/users", new_user_body("b@example.com", password="short"), format="json").status_code == 400


def test_only_people_with_users_manage_can_use_these_routes(lead, viewer):
    assert lead.get("/api/users").status_code == 403
    assert viewer.post("/api/users", new_user_body(), format="json").status_code == 403
    assert lead.get("/api/roles").status_code == 403


def test_an_admin_lists_users_and_roles_with_their_permissions(admin_client, lead):
    emails = [u["email"] for u in admin_client.get("/api/users").json()]
    assert "lead@example.com" in emails
    roles = {r["name"]: r["permissions"] for r in admin_client.get("/api/roles").json()}
    assert "case.create" in roles["Lead Investigator"] and "users.manage" in roles["Admin"]


def test_a_role_change_takes_effect_on_the_next_request(admin_client, lead):
    user_id = str(User.objects.get(email="lead@example.com").id)
    response = admin_client.patch(f"/api/users/{user_id}", {"role_id": role_id("Viewer")}, format="json")
    assert response.status_code == 200 and response.json()["role"] == "Viewer"
    assert lead.post("/api/cases", CASE_BODY, format="json").status_code == 403


def test_a_disabled_user_is_locked_out_at_once(admin_client, lead):
    user_id = str(User.objects.get(email="lead@example.com").id)
    assert admin_client.patch(f"/api/users/{user_id}", {"status": "disabled"}, format="json").status_code == 200
    assert lead.get("/api/cases").status_code in (401, 403)
    assert admin_client.patch(f"/api/users/{user_id}", {"status": "active"}, format="json").status_code == 200


def test_an_admin_cannot_demote_or_disable_themselves(admin_client):
    mine = f"/api/users/{User.objects.get(email='admin@example.com').id}"
    assert admin_client.patch(mine, {"role_id": role_id("Viewer")}, format="json").status_code == 400
    assert admin_client.patch(mine, {"status": "disabled"}, format="json").status_code == 400
    assert admin_client.patch(mine, {"name": "A Better Name"}, format="json").status_code == 200


def test_demoting_another_admin_is_allowed_while_one_admin_remains(admin_client):
    second = make_user("admin2@example.com", "Admin")
    assert admin_client.patch(f"/api/users/{second.id}", {"role_id": role_id("Viewer")}, format="json").status_code == 200
    # one admin is left: that is the signed-in one, who cannot be touched by themselves
    assert User.objects.filter(role__name="Admin", status="active").count() == 1


# ---- members of a case ---------------------------------------------------------------------

@pytest.fixture
def case_id(lead):
    return lead.post("/api/cases", CASE_BODY, format="json").json()["id"]


def test_a_lead_adds_a_colleague_who_then_sees_the_case(lead, case_id, roles):
    make_user("colleague@example.com", "Investigator")
    colleague = signed_in_client("colleague@example.com")
    assert colleague.get(f"/api/cases/{case_id}").status_code == 404  # not a member yet
    added = lead.post(f"/api/cases/{case_id}/members", {"email": "Colleague@example.com"}, format="json")
    assert added.status_code == 201 and added.json()["is_lead"] is False
    assert colleague.get(f"/api/cases/{case_id}").status_code == 200
    assert len(colleague.get(f"/api/cases/{case_id}/members").json()) == 2


def test_adding_twice_or_an_unknown_email_is_refused(lead, case_id, roles):
    make_user("colleague@example.com", "Investigator")
    lead.post(f"/api/cases/{case_id}/members", {"email": "colleague@example.com"}, format="json")
    assert lead.post(f"/api/cases/{case_id}/members", {"email": "colleague@example.com"}, format="json").status_code == 400
    assert lead.post(f"/api/cases/{case_id}/members", {"email": "nobody@example.com"}, format="json").status_code == 404


def test_members_without_case_manage_cannot_add_or_remove(lead, case_id, roles):
    make_user("colleague@example.com", "Investigator")
    lead.post(f"/api/cases/{case_id}/members", {"email": "colleague@example.com"}, format="json")
    colleague = signed_in_client("colleague@example.com")
    assert colleague.post(f"/api/cases/{case_id}/members", {"email": "lead@example.com"}, format="json").status_code == 403


def test_removing_a_member_works_but_the_last_lead_stays(lead, case_id, roles):
    colleague = make_user("colleague@example.com", "Investigator")
    lead.post(f"/api/cases/{case_id}/members", {"email": "colleague@example.com"}, format="json")
    assert lead.delete(f"/api/cases/{case_id}/members/{colleague.id}").status_code == 204
    me = lead.get("/api/auth/me").json()["id"]
    assert lead.delete(f"/api/cases/{case_id}/members/{me}").status_code == 409  # a case keeps its lead


def test_a_stranger_cannot_even_see_the_member_list(other_lead, case_id):
    assert other_lead.get(f"/api/cases/{case_id}/members").status_code == 404


def test_me_lists_the_permissions_the_screens_need(lead, viewer):
    assert "case.create" in lead.get("/api/auth/me").json()["permissions"]
    assert "case.create" not in viewer.get("/api/auth/me").json()["permissions"]
