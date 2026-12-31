from datetime import timedelta

import pytest
from django.contrib.sessions.backends.db import SessionStore
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import LoginAttempt, LoginOutcome, Role, User, UserStatus
from accounts.mutation import AuthMutationService

PASSWORD = "a-long-test-password"


@pytest.fixture
def user(db):
    role = Role.objects.create(name="Investigator")
    return User.objects.create_user("Sam@Example.com", PASSWORD, name="Sam", role=role)


def sign_in(client: APIClient, email="sam@example.com", password=PASSWORD):
    client.get("/api/auth/csrf")
    token = client.cookies["csrftoken"].value
    return client.post(
        "/api/auth/sign-in",
        {"email": email, "password": password},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )


def test_password_is_stored_as_argon2id(user):
    assert user.password.startswith("argon2$argon2id$")
    assert PASSWORD not in user.password


def test_sign_in_works_and_me_returns_the_person(user):
    client = APIClient(enforce_csrf_checks=True)
    assert sign_in(client).status_code == 200
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "sam@example.com"
    assert me.json()["role"] == "Investigator"


def test_me_needs_sign_in(db):
    assert APIClient().get("/api/auth/me").status_code == 403


def test_sign_in_needs_the_csrf_token(user):
    client = APIClient(enforce_csrf_checks=True)
    response = client.post(
        "/api/auth/sign-in", {"email": "sam@example.com", "password": PASSWORD}, format="json"
    )
    assert response.status_code == 403


def test_wrong_password_gives_a_plain_sentence_and_is_recorded(user):
    response = sign_in(APIClient(enforce_csrf_checks=True), password="nope-nope-nope")
    assert response.status_code == 401
    assert response.json()["detail"] == "The email or password is wrong."
    attempt = LoginAttempt.objects.get()
    assert attempt.outcome == LoginOutcome.WRONG_PASSWORD
    assert "nope" not in attempt.email


def test_unknown_email_gives_the_same_sentence(db):
    response = sign_in(APIClient(enforce_csrf_checks=True), email="who@example.com")
    assert response.json()["detail"] == "The email or password is wrong."
    assert LoginAttempt.objects.get().outcome == LoginOutcome.UNKNOWN_EMAIL


def test_five_wrong_passwords_lock_for_15_minutes(user, rf):
    now = timezone.now()
    for _ in range(5):
        result = AuthMutationService.sign_in(rf.post("/"), "sam@example.com", "bad", None, now)
    assert "locked for 15 minutes" in result.message
    # the right password is refused while locked
    locked = AuthMutationService.sign_in(rf.post("/"), "sam@example.com", PASSWORD, None, now)
    assert locked.outcome == LoginOutcome.LOCKED
    assert "Try again in 15 minutes" in locked.message
    # 16 minutes later it works again
    later = now + timedelta(minutes=16)
    request = rf.post("/")
    request.session = SessionStore()  # login() needs a session
    result = AuthMutationService.sign_in(request, "sam@example.com", PASSWORD, None, later)
    assert result.outcome == LoginOutcome.SUCCESS


def test_disabled_account_is_refused(user):
    user.status = UserStatus.DISABLED
    user.save()
    response = sign_in(APIClient(enforce_csrf_checks=True))
    assert response.status_code == 403
    assert "disabled" in response.json()["detail"]


def test_signing_out_one_device_keeps_the_other_signed_in(user):
    phone, laptop = APIClient(enforce_csrf_checks=True), APIClient(enforce_csrf_checks=True)
    sign_in(phone)
    sign_in(laptop)
    phone.post("/api/auth/sign-out", HTTP_X_CSRFTOKEN=phone.cookies["csrftoken"].value)
    assert phone.get("/api/auth/me").status_code == 403
    assert laptop.get("/api/auth/me").status_code == 200


def test_every_outcome_is_recorded(user):
    client = APIClient(enforce_csrf_checks=True)
    sign_in(client, password="wrong-wrong")
    sign_in(client)
    assert sorted(LoginAttempt.objects.values_list("outcome", flat=True)) == ["success", "wrong_password"]
