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


def test_colours_read_from_a_picture_are_saved_on_the_observation(lead, case_id, monkeypatch):
    from processing.mutation import ProcessingMutationService

    blue = {"upper_colour": {"value": "blue", "confidence": 0.8}, "lower_colour": {"value": "black", "confidence": 0.7}}
    monkeypatch.setattr(
        inference, "detect_picture",
        lambda path: {"width": 640, "height": 480, "detections": [
            {"object_class": "person", "confidence": 0.9, "box": [100, 50, 220, 400], "on_person": False, "colours": blue},
            {"object_class": "car", "confidence": 0.8, "box": [300, 200, 600, 400], "on_person": False},
        ]},
    )
    response = lead.post(
        f"/api/cases/{case_id}/evidence",
        {"kind": "image", "title": "Gate", "file": SimpleUploadedFile("a.png", PNG)},
        format="multipart",
    )
    ProcessingMutationService.process(response.json()["id"])
    person = Observation.objects.get(object_class="person")
    assert person.attributes["upper_colour"]["value"] == "blue" and person.attributes["lower_colour"]["value"] == "black"
    assert Observation.objects.get(object_class="car").attributes == {}  # no colour answer: nothing invented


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


def test_retry_only_for_finished_evidence(lead, case_id, monkeypatch):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    url = f"/api/cases/{case_id}/evidence/{item['id']}/retry"
    assert lead.post(url, {}, format="json").status_code == 409  # still queued, not finished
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


# ---- video -------------------------------------------------------------------------------

import shutil
import subprocess
from datetime import datetime, timedelta, timezone

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="no ffmpeg")


def a_track(track_id, cls, start, end, holder=None):
    return {
        "track_id": track_id, "object_class": cls, "start": start, "end": end, "confidence": 0.9,
        "direction": "left to right", "samples": [[start, 1, 2, 3, 4], [end, 5, 6, 7, 8]],
        "width": 160, "height": 120, "holder": holder,
    }


def add_video(lead, case_id, recorded_at=None, correction=0):
    clip = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-f", "mp4", "-movflags", "frag_keyframe+empty_moov", "-"],
        capture_output=True, check=True,
    ).stdout
    camera = lead.post(
        f"/api/cases/{case_id}/cameras", {"name": "Cam 1", "clock_correction_seconds": correction}, format="json"
    ).json()["id"]
    body = {"kind": "video", "title": "Gate", "file": SimpleUploadedFile("g.mp4", clip), "camera_id": camera}
    if recorded_at:
        body["recorded_at"] = recorded_at
    return lead.post(f"/api/cases/{case_id}/evidence", body, format="multipart").json()


@needs_ffmpeg
def test_a_video_gives_one_observation_per_track_with_real_times(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    tracks = [a_track(1, "person", 0.5, 4.0), a_track(2, "backpack", 0.5, 4.0, holder=1)]
    monkeypatch.setattr(inference, "read_video", lambda p: {"width": 160, "height": 120, "frames_read": 20, "tracks": tracks})
    with django_capture_on_commit_callbacks(execute=True):
        item = add_video(lead, case_id, recorded_at="2026-01-02T22:10:00+05:30", correction=30)
    assert Evidence.objects.get(id=item["id"]).status == "ready"
    person = Observation.objects.get(evidence_id=item["id"], object_class="person")
    bag = Observation.objects.get(evidence_id=item["id"], object_class="backpack")
    start = datetime(2026, 1, 2, 22, 10, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    # real time = recorded at + camera clock correction + position in the video
    assert person.starts_at == start + timedelta(seconds=30.5) and person.ends_at == start + timedelta(seconds=34)
    assert bag.parent_id == person.id and person.source == "video"
    assert Observation.objects.filter(evidence_id=item["id"]).count() == 2


@needs_ffmpeg
def test_video_colours_are_saved_and_a_black_and_white_video_says_so(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    track = a_track(1, "person", 0.5, 4.0)
    track["colours"] = {"upper_colour": {"value": "blue", "confidence": 0.8}, "lower_colour": {"value": "black", "confidence": 0.6}}
    monkeypatch.setattr(
        inference, "read_video",
        lambda p: {"width": 160, "height": 120, "frames_read": 20, "tracks": [track],
                   "colour_report": {"monochrome": True, "frames_used": 5}},
    )
    with django_capture_on_commit_callbacks(execute=True):
        item = add_video(lead, case_id, recorded_at="2026-01-02T22:10:00+05:30")
    person = Observation.objects.get(evidence_id=item["id"])
    assert person.attributes["upper_colour"]["value"] == "blue" and person.attributes["direction"]["value"]
    assert "black and white" in Evidence.objects.get(id=item["id"]).status_message


@needs_ffmpeg
def test_a_video_without_a_recording_time_is_searchable_but_has_no_times(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(
        inference, "read_video",
        lambda p: {"width": 160, "height": 120, "frames_read": 5, "tracks": [a_track(1, "car", 1, 3)]},
    )
    with django_capture_on_commit_callbacks(execute=True):
        item = add_video(lead, case_id)
    stored = Evidence.objects.get(id=item["id"])
    assert stored.status == "ready" and "no recording time" in stored.status_message
    obs = Observation.objects.get(evidence_id=item["id"])
    assert obs.starts_at is None and obs.ends_at is None


@needs_ffmpeg
def test_reading_a_video_twice_never_doubles_the_observations(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    from processing.mutation import ProcessingMutationService

    monkeypatch.setattr(
        inference, "read_video",
        lambda p: {"width": 160, "height": 120, "frames_read": 5, "tracks": [a_track(1, "person", 1, 3)]},
    )
    with django_capture_on_commit_callbacks(execute=True):
        item = add_video(lead, case_id)
    ProcessingMutationService.process(item["id"])
    assert Observation.objects.filter(evidence_id=item["id"]).count() == 1


def add_scan(client, case_id, name="fir.png", content=PNG):
    return client.post(
        f"/api/cases/{case_id}/evidence",
        {"kind": "statement", "title": "FIR page 1", "witness_label": "Witness 1",
         "file": SimpleUploadedFile(name, content)},
    )


def test_a_photo_of_a_paper_statement_is_read_into_text_and_then_into_observations(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(inference, "read_picture_text", lambda path: TEXT)
    with django_capture_on_commit_callbacks(execute=True):
        response = add_scan(lead, case_id)
    assert response.status_code == 201
    item = Evidence.objects.get(id=response.json()["id"])
    assert item.status == "ready" and item.text == TEXT
    assert "Check them against the paper" in item.status_message
    assert item.file_path.endswith(".png") and item.sha256  # the original picture is kept as it came
    assert Observation.objects.filter(evidence=item).count() == 2
    assert "read_text" not in ProcessingRun.objects.get().details  # the text is not copied into the run


def test_a_photo_with_no_readable_writing_fails_with_a_plain_sentence(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    monkeypatch.setattr(inference, "read_picture_text", lambda path: "   ")
    with django_capture_on_commit_callbacks(execute=True):
        response = add_scan(lead, case_id)
    item = Evidence.objects.get(id=response.json()["id"])
    assert item.status == "failed" and "No writing could be read" in item.status_message
    assert Observation.objects.filter(evidence=item).count() == 0


def test_a_statement_photo_must_really_be_a_picture_and_a_pdf_is_refused(lead, case_id):
    fake = add_scan(lead, case_id, name="fir.png", content=b"not a picture at all")
    assert fake.status_code == 400
    pdf = add_scan(lead, case_id, name="fir.pdf", content=b"%PDF-1.4")
    assert pdf.status_code == 400


def test_a_statement_with_one_time_stamps_its_observations_and_saves_the_time_and_place(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    text = "Near Station Road it was 4:26 PM on 28 December 2026. The man wore a blue hoodie."

    def spans(t):
        def span(words, tag):
            start = t.index(words)
            return {"tag": tag, "text": words, "start": start, "end": start + len(words), "confidence": 0.95}
        return [span("Station Road", "PLACE"), span("blue", "COLOUR"), span("hoodie", "CLOTHING")]

    monkeypatch.setattr(inference, "read_statement", spans)
    with django_capture_on_commit_callbacks(execute=True):
        item = add_statement(lead, case_id, text)
    saved = Evidence.objects.get(id=item["id"])
    assert saved.facts["places"][0]["text"] == "Station Road"
    assert saved.facts["times"][0]["from"].startswith("2026-12-28T16:26")
    (row,) = Observation.objects.filter(evidence_id=item["id"])
    assert row.starts_at is not None and not row.time_is_approximate
    detail = lead.get(f"/api/cases/{case_id}/evidence/{item['id']}").json()
    assert detail["facts"]["times"][0]["text"] == "4:26 PM"


def test_a_statement_with_two_times_leaves_the_observations_unstamped(
    lead, case_id, monkeypatch, django_capture_on_commit_callbacks
):
    text = "He came at 4:00 pm and left at 4:45 pm in a blue hoodie."
    monkeypatch.setattr(inference, "read_statement", lambda t: [
        {"tag": "COLOUR", "text": "blue", "start": t.index("blue"), "end": t.index("blue") + 4, "confidence": 0.9},
        {"tag": "CLOTHING", "text": "hoodie", "start": t.index("hoodie"), "end": t.index("hoodie") + 6, "confidence": 0.9},
    ])
    with django_capture_on_commit_callbacks(execute=True):
        item = add_statement(lead, case_id, text)
    assert len(Evidence.objects.get(id=item["id"]).facts["times"]) == 2
    assert Observation.objects.get(evidence_id=item["id"]).starts_at is None  # never guessed


def test_finished_evidence_can_be_read_again_and_the_result_is_replaced(lead, case_id, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        item = add_statement(lead, case_id)
    assert Evidence.objects.get(id=item["id"]).status == "ready"
    with django_capture_on_commit_callbacks(execute=True):
        assert lead.post(f"/api/cases/{case_id}/evidence/{item['id']}/retry", {}, format="json").status_code == 200
    assert Evidence.objects.get(id=item["id"]).status == "ready"
    assert Observation.objects.filter(evidence_id=item["id"]).count() == 2  # replaced, never doubled
    assert ProcessingRun.objects.count() == 2  # both readings stay on record


def add_picture(client, case_id, **extra):
    return client.post(
        f"/api/cases/{case_id}/evidence",
        {"kind": "image", "title": "P1", "file": SimpleUploadedFile("a.png", PNG, content_type="image/png"), **extra},
        format="multipart",
    ).json()


def test_edit_time_reads_the_picture_again(lead, case_id):
    from processing.mutation import ProcessingMutationService

    item = add_picture(lead, case_id, recorded_at="2024-08-15T22:06:00+05:30")
    ProcessingMutationService.process(item["id"])
    url = f"/api/cases/{case_id}/evidence/{item['id']}/edit"
    assert lead.post(url, {"recorded_at": "2022-08-15T22:06:00+05:30"}, format="json").status_code == 200
    saved = Evidence.objects.get(id=item["id"])
    assert saved.recorded_at.year == 2022 and saved.status == "queued"
    ProcessingMutationService.process(item["id"])
    assert Observation.objects.filter(evidence_id=item["id"]).first().starts_at.year == 2022
    log = ActivityLog.objects.get(action="evidence.edited")
    assert "2022" not in log.sentence and "P1" not in log.sentence  # no values in the log


def test_edit_name_and_label_need_no_new_reading(lead, case_id):
    from processing.mutation import ProcessingMutationService

    item = add_statement(lead, case_id)
    ProcessingMutationService.process(item["id"])
    url = f"/api/cases/{case_id}/evidence/{item['id']}/edit"
    response = lead.post(url, {"title": "Resident statement", "witness_label": "Witness 7"}, format="json")
    assert response.status_code == 200
    saved = Evidence.objects.get(id=item["id"])
    assert (saved.title, saved.witness_label, saved.status) == ("Resident statement", "Witness 7", "ready")
    assert Observation.objects.filter(evidence_id=item["id"]).count() == 2  # untouched
    assert lead.post(url, {"title": "  "}, format="json").status_code == 400
    assert lead.post(url, {"witness_label": ""}, format="json").status_code == 400
    assert lead.post(url, {"recorded_at": "2022-08-15T22:06:00+05:30"}, format="json").status_code == 400
    assert lead.post(url, {"camera_id": None}, format="json").status_code == 400


def test_edit_camera_rules(lead, case_id):
    from processing.mutation import ProcessingMutationService

    camera = lead.post(f"/api/cases/{case_id}/cameras", {"name": "Door", "place": "Elm", "clock_correction_seconds": 0}, format="json").json()
    item = add_picture(lead, case_id)
    url = f"/api/cases/{case_id}/evidence/{item['id']}/edit"
    assert lead.post(url, {"camera_id": camera["id"]}, format="json").status_code == 400  # still queued
    ProcessingMutationService.process(item["id"])
    assert lead.post(url, {"camera_id": "00000000-0000-0000-0000-000000000001"}, format="json").status_code == 400
    assert lead.post(url, {"camera_id": camera["id"], "title": "Door photo"}, format="json").status_code == 200
    saved = Evidence.objects.get(id=item["id"])
    assert str(saved.camera_id) == camera["id"] and saved.title == "Door photo" and saved.status == "queued"


def test_edit_needs_permission_and_membership(lead, viewer, other_lead, case_id):
    item = add_statement(lead, case_id)
    url = f"/api/cases/{case_id}/evidence/{item['id']}/edit"
    assert other_lead.post(url, {"title": "x"}, format="json").status_code == 404
    CaseMember.objects.create(case_id=case_id, user=make_user("v4@example.com", "Viewer"))
    assert signed_in_client("v4@example.com").post(url, {"title": "x"}, format="json").status_code == 403
    lead.post(f"/api/cases/{case_id}/evidence/{item['id']}/withdraw", {"reason": "Wrong"}, format="json")
    assert lead.post(url, {"title": "x"}, format="json").status_code == 400  # withdrawn
