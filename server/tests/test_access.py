"""People ask for access and choose their own password. An admin only approves or rejects."""
import pytest
from rest_framework.test import APIClient

from accounts.models import PasswordReset, Role, User
from activity.models import ActivityLog
from conftest import make_user, signed_in_client

PW = "my-own-long-password"


def anon():
    client = APIClient(enforce_csrf_checks=False)
    client.get("/api/auth/csrf")
    return client


def ask(client=None, email="newcomer@example.com", password=PW, **extra):
    body = {"name": "New Comer", "email": email, "organisation": "CID Musa", "password": password, **extra}
    return (client or anon()).post("/api/auth/request-access", body, format="json")


def role(name):
    return str(Role.objects.get(name=name).id)


def sign_in(email, password=PW):
    return anon().post("/api/auth/sign-in", {"email": email, "password": password}, format="json")


def test_a_request_makes_a_waiting_account_whose_password_is_only_a_hash(roles):
    assert ask().status_code == 202
    user = User.objects.get(email="newcomer@example.com")
    assert user.status == "pending" and user.role is None and user.organisation == "CID Musa"
    assert user.password.startswith("argon2$") and PW not in user.password
    assert not ActivityLog.objects.filter(sentence__icontains="newcomer").exists()  # the log holds no email


def test_a_waiting_person_cannot_sign_in_and_is_told_why_only_with_the_right_password(roles):
    ask()
    right = sign_in("newcomer@example.com")
    assert right.status_code == 403 and "waiting" in right.json()["detail"]
    wrong = sign_in("newcomer@example.com", "not-the-password")
    assert wrong.status_code == 401  # a stranger cannot learn who has asked


def test_the_answer_is_the_same_for_a_new_email_and_an_existing_account(roles, lead):
    new = ask(email="someone@example.com").json()
    existing = ask(email="lead@example.com", password="attacker-password-1").json()
    assert new == existing  # the screen never says who already has an account
    assert User.objects.get(email="lead@example.com").status == "active"
    assert not User.objects.get(email="lead@example.com").check_password("attacker-password-1")  # nothing changed


def test_an_admin_approves_with_a_role_then_the_person_signs_in_with_their_own_password(admin):
    ask()
    waiting = User.objects.get(email="newcomer@example.com")
    assert admin.post(f"/api/users/{waiting.id}/approve", {"role_id": role("Lead Investigator")}, format="json").status_code == 200
    assert sign_in("newcomer@example.com").status_code == 200
    assert ActivityLog.objects.filter(action="user.approved").exists()


def test_a_rejected_person_cannot_sign_in_but_may_ask_again(admin):
    ask()
    waiting = User.objects.get(email="newcomer@example.com")
    admin.post(f"/api/users/{waiting.id}/reject")
    assert "not approved" in sign_in("newcomer@example.com").json()["detail"]
    ask(password="a-different-long-password")
    waiting.refresh_from_db()
    assert waiting.status == "pending" and waiting.check_password("a-different-long-password")


def test_only_a_waiting_request_can_be_approved(admin, lead):
    other = User.objects.get(email="lead@example.com")
    assert admin.post(f"/api/users/{other.id}/approve", {"role_id": role("Viewer")}, format="json").status_code == 400


def test_only_people_who_manage_users_see_or_decide_requests(lead, viewer):
    ask()
    waiting = User.objects.get(email="newcomer@example.com")
    assert lead.post(f"/api/users/{waiting.id}/approve", {"role_id": role("Viewer")}, format="json").status_code == 403
    assert viewer.post(f"/api/users/{waiting.id}/reject").status_code == 403
    assert lead.get("/api/users").status_code == 403


def test_a_waiting_request_cannot_be_edited_around_the_approval(admin):
    ask()
    waiting = User.objects.get(email="newcomer@example.com")
    assert admin.patch(f"/api/users/{waiting.id}", {"status": "active"}, format="json").status_code == 400


def test_a_weak_password_is_refused_and_the_list_is_capped(roles, monkeypatch):
    assert ask(password="short").status_code == 400
    from accounts import mutation

    monkeypatch.setattr(mutation, "MAX_WAITING", 1)
    assert ask(email="one@example.com").status_code == 202
    assert ask(email="two@example.com").status_code == 400
    assert not User.objects.filter(email="two@example.com").exists()


# ---- password reset with a one-time code (the admin never sets or learns a password) ----

def test_a_reset_code_lets_the_person_choose_a_new_password_once(admin, lead):
    target = User.objects.get(email="lead@example.com")
    code = admin.post(f"/api/users/{target.id}/reset-code").json()["code"]
    assert PasswordReset.objects.get().code_hash != code.replace("-", "")  # only a scrambled copy is kept
    device = signed_in_client("lead@example.com")
    body = {"email": "lead@example.com", "code": code, "new_password": "brand-new-long-password"}
    assert anon().post("/api/auth/reset-password", body, format="json").status_code == 204
    assert device.get("/api/auth/me").status_code in (401, 403)  # every old session ended
    assert sign_in("lead@example.com", "brand-new-long-password").status_code == 200
    assert anon().post("/api/auth/reset-password", body, format="json").status_code == 400  # the code worked once
    log = " ".join(e.sentence + e.action for e in ActivityLog.objects.all())
    assert "user.reset_allowed" in log and "user.password_reset" in log
    assert code not in log and "brand-new" not in log


def test_a_wrong_or_expired_code_or_someone_elses_code_is_refused(admin, lead, viewer):
    from datetime import timedelta
    from django.utils import timezone

    target = User.objects.get(email="lead@example.com")
    code = admin.post(f"/api/users/{target.id}/reset-code").json()["code"]
    good = {"email": "lead@example.com", "code": code, "new_password": "brand-new-long-password"}
    assert anon().post("/api/auth/reset-password", {**good, "code": "AAAA-BBBB-CCCC"}, format="json").status_code == 400
    assert anon().post("/api/auth/reset-password", {**good, "email": "viewer@example.com"}, format="json").status_code == 400
    PasswordReset.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert anon().post("/api/auth/reset-password", good, format="json").status_code == 400


def test_a_new_code_cancels_the_old_one_and_only_admins_can_make_one(admin, lead):
    target = User.objects.get(email="lead@example.com")
    first = admin.post(f"/api/users/{target.id}/reset-code").json()["code"]
    admin.post(f"/api/users/{target.id}/reset-code")
    body = {"email": "lead@example.com", "code": first, "new_password": "brand-new-long-password"}
    assert anon().post("/api/auth/reset-password", body, format="json").status_code == 400
    assert lead.post(f"/api/users/{target.id}/reset-code").status_code == 403


# ---- the role a person asks for is only a hint ----

def test_the_role_asked_for_is_kept_and_shown_but_the_admin_still_decides(admin):
    ask(requested_role="Viewer")
    row = next(u for u in admin.get("/api/users").json() if u["email"] == "newcomer@example.com")
    assert row["requested_role"] == "Viewer" and row["role"] is None and row["status"] == "pending"
    assert admin.post(f"/api/users/{row['id']}/approve", {"role_id": role("Investigator")}, format="json").status_code == 200
    assert User.objects.get(email="newcomer@example.com").role.name == "Investigator"  # not what they asked for


def test_nobody_can_ask_to_be_an_admin_or_invent_a_role(roles):
    assert ask(requested_role="Admin").status_code == 400
    assert ask(requested_role="Superuser").status_code == 400
    assert ask(email="none@example.com").status_code == 202  # leaving it empty is allowed
