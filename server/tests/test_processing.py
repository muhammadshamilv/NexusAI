import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from activity.models import ActivityLog
from cases.models import CaseMember
from evidence.models import Evidence
from observations.models import Observation
from processing import inference
from processing.models import ProcessingRun

from conftest import CASE_BODY, make_user, signed_in_client

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
TEXT = "The suspect carried a black backpack and wore a blue hoodie"


def fake_spans(text):
    def span(words, tag):
        start = text.index(words)
        return {"tag": tag, "text": words, "start": start, "end": start + len(words), "confidence": 0.95}
    return [span("black", "COLOUR"), span("backpack", "OBJECT"), span("blue", "COLOUR"), span("hoodie", "CLOTHING")]


@pytest.fixture(autouse=True)
def fake_models(monkeypatch):
    """Stand-ins for the real models, so tests need no GPU and no model file."""
    monkeypatch.setattr(inference, "read_statement", lambda text: fake_spans(TEXT))
    monkeypatch.setattr(
        inference, "detect_picture",
        lambda path: {"width": 640, "height": 480, "detections": [
            {"object_class": "person", "confidence": 0.9, "box": [100, 50, 220, 400], "on_person": False},
            {"object_class": "backpack", "confidence": 0.3, "box": [110, 120, 180, 220], "on_person": True},
            {"object_class": "car", "confidence": 0.8, "box": [300, 200, 600, 400], "on_person": False},
        ]},
    )


@pytest.fixture
def case_id(lead):
    return lead.post("/api/cases", CASE_BODY, format="json").json()["id"]


def add_statement(client, case_id, text=TEXT):
    return client.post(
        f"/api/cases/{case_id}/evidence",
        {"kind": "statement", "title": "S1", "text": text, "witness_label": "Witness 1"},
        format="json",
    ).json()


def test_upload_is_read_by_the_worker_after_the_save(lead, case_id, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        item = add_statement(lead, case_id)
    assert Evidence.objects.get(id=item["id"]).status == "ready"
    rows = Observation.objects.filter(evidence_id=item["id"]).order_by("text_start")
    assert [r.object_class for r in rows] == ["backpack", "person"]
    assert rows[0].attributes["colour"]["value"] == "black"
    assert rows[1].attributes["upper_colour"]["value"] == "blue"
    run = ProcessingRun.objects.get()
    assert run.outcome == "succeeded" and run.observation_count == 2
    assert run.model_versions["statement_reader"]  # every observation can be traced to a model version
    assert ActivityLog.objects.filter(action="evidence.processed", actor__isnull=True).exists()


def test_a_second_run_replaces_the_observations_it_never_adds(lead, case_id):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    for _ in range(3):
        ProcessingMutationService.process(item["id"])
    assert Observation.objects.filter(evidence_id=item["id"]).count() == 2
    assert ProcessingRun.objects.count() == 3  # three attempts are all on record


def test_a_picture_gives_boxes_and_attaches_the_bag_to_the_person(lead, case_id):
    from processing.mutation import ProcessingMutationService

    response = lead.post(
        f"/api/cases/{case_id}/evidence",
        {"kind": "image", "title": "Gate", "file": SimpleUploadedFile("a.png", PNG)},
        format="multipart",
    )
    ProcessingMutationService.process(response.json()["id"])
    rows = {r.object_class: r for r in Observation.objects.all()}
    assert set(rows) == {"person", "backpack", "car"}
    assert rows["backpack"].parent_id == rows["person"].id
    assert rows["car"].parent_id is None
    assert rows["person"].box["width"] == 640 and rows["person"].source == "image"


def test_a_failure_gives_a_plain_sentence_and_saves_nothing_half_done(lead, case_id, monkeypatch):
    from processing.mutation import ProcessingMutationService

    def broken(text):
        raise RuntimeError("model file corrupt")

    monkeypatch.setattr(inference, "read_statement", broken)
    item = add_statement(lead, case_id)
    ProcessingMutationService.process(item["id"])
    saved = Evidence.objects.get(id=item["id"])
    assert saved.status == "failed" and "failed" in saved.status_message
    assert "corrupt" not in saved.status_message  # technical reasons are not shown to people
    assert ProcessingRun.objects.get().outcome == "failed"
    assert Observation.objects.count() == 0


def test_withdrawn_evidence_is_not_read(lead, case_id):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    lead.post(f"/api/cases/{case_id}/evidence/{item['id']}/withdraw", {"reason": "Wrong case"}, format="json")
    ProcessingMutationService.process(item["id"])
    assert Observation.objects.count() == 0 and ProcessingRun.objects.count() == 0


def test_retry_only_for_failed_evidence(lead, case_id, monkeypatch):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    url = f"/api/cases/{case_id}/evidence/{item['id']}/retry"
    assert lead.post(url, {}, format="json").status_code == 409  # still queued, not failed
    monkeypatch.setattr(inference, "read_statement", lambda t: (_ for _ in ()).throw(RuntimeError("x")))
    ProcessingMutationService.process(item["id"])
    monkeypatch.setattr(inference, "read_statement", lambda t: fake_spans(TEXT))
    assert Evidence.objects.get(id=item["id"]).status == "failed"
    assert lead.post(url, {}, format="json").status_code == 200  # on_commit does not run in this test
    assert Evidence.objects.get(id=item["id"]).status == "queued"


def test_retry_needs_permission_and_membership(lead, viewer, other_lead, case_id):
    item = add_statement(lead, case_id)
    url = f"/api/cases/{case_id}/evidence/{item['id']}/retry"
    assert other_lead.post(url, {}, format="json").status_code == 404
    CaseMember.objects.create(case_id=case_id, user=make_user("v3@example.com", "Viewer"))
    assert signed_in_client("v3@example.com").post(url, {}, format="json").status_code == 403


def test_observations_list_is_for_members_only_and_can_filter(lead, other_lead, case_id):
    from processing.mutation import ProcessingMutationService

    first = add_statement(lead, case_id)
    second = add_statement(lead, case_id, text=TEXT + " again")
    ProcessingMutationService.process(first["id"])
    ProcessingMutationService.process(second["id"])
    url = f"/api/cases/{case_id}/observations"
    assert len(lead.get(url).json()) == 4
    assert len(lead.get(url + f"?evidence={first['id']}").json()) == 2
    assert other_lead.get(url).status_code == 404


def test_withdrawn_evidence_leaves_the_observation_list(lead, case_id):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    ProcessingMutationService.process(item["id"])
    lead.post(f"/api/cases/{case_id}/evidence/{item['id']}/withdraw", {"reason": "Wrong case"}, format="json")
    assert lead.get(f"/api/cases/{case_id}/observations").json() == []


def test_the_demo_command_makes_a_case_and_reads_its_statement(roles, django_capture_on_commit_callbacks):
    from django.core.management import call_command

    make_user("demo@example.com", "Lead Investigator")
    with django_capture_on_commit_callbacks(execute=True):
        call_command("load_demo_case", email="demo@example.com", verbosity=0)
    with django_capture_on_commit_callbacks(execute=True):
        call_command("load_demo_case", email="demo@example.com", verbosity=0)  # twice: nothing is duplicated
    assert Observation.objects.count() == 2
    assert Evidence.objects.get().status == "ready"
