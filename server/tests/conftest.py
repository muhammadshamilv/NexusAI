import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from accounts.models import Role, User

PASSWORD = "a-long-test-password"


def make_user(email: str, role_name: str) -> User:
    return User.objects.create_user(
        email, PASSWORD, name=email.split("@")[0], role=Role.objects.get(name=role_name)
    )


def signed_in_client(email: str) -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    client.get("/api/auth/csrf")
    token = client.cookies["csrftoken"].value
    response = client.post(
        "/api/auth/sign-in",
        {"email": email, "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 200
    # Signing in changes the CSRF token, so read the new one. Every write sends it.
    client.defaults["HTTP_X_CSRFTOKEN"] = client.cookies["csrftoken"].value
    return client


@pytest.fixture
def roles(db):
    call_command("seed", verbosity=0)


@pytest.fixture
def lead(roles):
    make_user("lead@example.com", "Lead Investigator")
    return signed_in_client("lead@example.com")


@pytest.fixture
def other_lead(roles):
    make_user("other@example.com", "Lead Investigator")
    return signed_in_client("other@example.com")


@pytest.fixture
def viewer(roles):
    make_user("viewer@example.com", "Viewer")
    return signed_in_client("viewer@example.com")


@pytest.fixture
def admin(roles):
    make_user("admin@example.com", "Admin")
    return signed_in_client("admin@example.com")


CASE_BODY = {
    "title": "Jewellery shop theft",
    "category": "theft",
    "scene_name": "Jewellery shop, Main Road",
    "incident_start": "2026-01-02T21:30:00+05:30",
}


@pytest.fixture(autouse=True)
def evidence_folder(settings, tmp_path):
    """Every test keeps its evidence files in its own temporary folder."""
    settings.EVIDENCE_ROOT = tmp_path / "evidence"


@pytest.fixture(autouse=True)
def run_jobs_at_once():
    """In tests the background worker is replaced by running the job right away."""
    from nexus.celery import app

    app.conf.task_always_eager = True
    yield
    app.conf.task_always_eager = False


@pytest.fixture(autouse=True)
def no_video_model(monkeypatch):
    """Tests never load a real model. A video, by default, has nobody in it."""
    from processing import inference

    monkeypatch.setattr(
        inference, "read_video", lambda path: {"width": 160, "height": 120, "frames_read": 20, "tracks": []}
    )


@pytest.fixture(autouse=True)
def no_picture_model(monkeypatch):
    """Tests never load the picture model: people get made-up numbers, and a search sentence gets none."""
    from processing import inference
    from search import embedding

    monkeypatch.setattr(inference, "embed_people", lambda crops: [[1.0, 0.0] for _ in crops])
    monkeypatch.setattr(embedding, "text_vector", lambda text: None)
