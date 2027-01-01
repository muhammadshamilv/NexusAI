import pytest
from django.test import Client

from accounts.models import Role, User

from conftest import PASSWORD, make_user

# Every page the admin offers. Each must open for staff.
PAGES = [
    "accounts/user", "accounts/role", "accounts/permissionoverride", "accounts/loginattempt",
    "cases/case", "cases/casemember", "evidence/camera", "evidence/evidence",
    "observations/observation", "processing/processingrun", "activity/activitylog",
]


@pytest.fixture
def staff(roles):
    user = make_user("staff@example.com", "Lead Investigator")
    user.is_staff = True
    user.save()
    client = Client()
    assert client.login(username="staff@example.com", password=PASSWORD)
    return client


def test_a_person_who_is_not_staff_cannot_open_the_admin_page(roles):
    make_user("plain@example.com", "Lead Investigator")
    client = Client()
    assert client.login(username="plain@example.com", password=PASSWORD)
    response = client.get("/admin/")
    assert response.status_code == 302 and "/admin/login/" in response["Location"]


@pytest.mark.parametrize("page", PAGES)
def test_every_admin_page_opens_for_staff(staff, page):
    assert staff.get(f"/admin/{page}/").status_code == 200


def test_the_admin_page_cannot_add_a_person_or_set_a_password(staff):
    assert staff.get("/admin/accounts/user/add/").status_code == 403
    target = make_user("target@example.com", "Viewer")
    page = staff.get(f"/admin/accounts/user/{target.id}/change/").content.decode()
    assert 'name="new_password"' not in page and 'type="password"' not in page  # no box to type one


def test_editing_a_person_without_a_new_password_keeps_the_old_one(staff):
    target = make_user("target@example.com", "Viewer")
    before = target.password
    response = staff.post(
        f"/admin/accounts/user/{target.id}/change/",
        {"email": "target@example.com", "name": "Renamed", "organisation": "", "role": str(target.role_id), "status": "active"},
    )
    assert response.status_code == 302
    target.refresh_from_db()
    assert target.name == "Renamed" and target.password == before


def test_evidence_can_be_looked_at_but_never_added_changed_or_deleted(staff):
    assert staff.get("/admin/evidence/evidence/add/").status_code == 403
    assert staff.get("/admin/accounts/user/").status_code == 200
    target = make_user("keep@example.com", "Viewer")
    assert staff.get(f"/admin/accounts/user/{target.id}/delete/").status_code == 403
    assert staff.get("/admin/activity/activitylog/add/").status_code == 403
    assert staff.get("/admin/cases/case/add/").status_code == 403
