import hashlib
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from activity.models import ActivityLog
from evidence.models import Evidence

from conftest import CASE_BODY, make_user, signed_in_client

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
JPG = b"\xff\xd8\xff\xe0" + b"\x01" * 200


@pytest.fixture
def case_id(lead):
    return lead.post("/api/cases", CASE_BODY, format="json").json()["id"]


def url(case_id, tail=""):
    return f"/api/cases/{case_id}/evidence{tail}"


def upload_picture(client, case_id, content=PNG, name="scene.png", **extra):
    body = {"kind": "image", "title": "Gate 2 photo", "file": SimpleUploadedFile(name, content), **extra}
    return client.post(url(case_id), body, format="multipart")


def upload_statement(client, case_id, text="I saw a man in a blue hoodie.", label="Witness 1", title="Statement"):
    return client.post(
        url(case_id),
        {"kind": "statement", "title": title, "text": text, "witness_label": label},
        format="json",
    )


def test_typed_statement_is_saved_with_its_hash(lead, case_id):
    response = upload_statement(lead, case_id)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued" and body["has_file"] is False
    assert body["sha256"] == hashlib.sha256(b"I saw a man in a blue hoodie.").hexdigest()
    assert body["text"].startswith("I saw")


def test_statement_needs_a_witness_label(lead, case_id):
    assert upload_statement(lead, case_id, label="").status_code == 400


def test_picture_is_stored_and_its_hash_matches_the_file(lead, case_id, settings):
    response = upload_picture(lead, case_id)
    assert response.status_code == 201
    body = response.json()
    assert body["sha256"] == hashlib.sha256(PNG).hexdigest()
    stored = settings.EVIDENCE_ROOT / f"{case_id}/{body['id']}.png"
    assert stored.read_bytes() == PNG  # the original, unchanged
    download = lead.get(url(case_id, f"/{body['id']}/file"))
    assert download.status_code == 200 and b"".join(download.streaming_content) == PNG


def test_the_real_content_is_checked_not_the_name(lead, case_id, settings):
    fake = upload_picture(lead, case_id, content=b"just some text pretending", name="photo.jpg")
    assert fake.status_code == 400 and "not a real" in fake.json()["detail"]
    assert Evidence.objects.count() == 0
    assert not list((settings.EVIDENCE_ROOT / ".staging").glob("*"))  # nothing left behind


def test_the_same_file_twice_is_refused_with_a_link_to_the_first(lead, case_id):
    first = upload_picture(lead, case_id).json()
    again = upload_picture(lead, case_id, name="copy.png")
    assert again.status_code == 409
    assert again.json()["existing_id"] == first["id"]
    assert Evidence.objects.count() == 1
    assert upload_statement(lead, case_id).status_code == 201
    assert upload_statement(lead, case_id, title="Again").status_code == 409


def test_a_txt_file_becomes_a_statement(lead, case_id):
    body = {
        "kind": "statement", "title": "Witness 2 statement", "witness_label": "Witness 2",
        "file": SimpleUploadedFile("w2.txt", "He ran towards the bus bay.".encode()),
    }
    response = lead.post(url(case_id), body, format="multipart")
    assert response.status_code == 201
    assert response.json()["text"] == "He ran towards the bus bay."


def test_video_is_not_available_yet_and_says_so(lead, case_id):
    response = lead.post(url(case_id), {"kind": "video", "title": "CCTV"}, format="json")
    assert response.status_code == 400


def test_opening_and_downloading_evidence_is_logged_without_the_text(lead, case_id):
    item = upload_statement(lead, case_id).json()
    lead.get(url(case_id, f"/{item['id']}"))
    actions = list(ActivityLog.objects.filter(entity_type="evidence").values_list("action", flat=True))
    assert actions.count("evidence.uploaded") == 1 and actions.count("evidence.opened") == 1
    for entry in ActivityLog.objects.all():
        assert "blue hoodie" not in entry.sentence


def test_a_viewer_calling_upload_directly_is_refused(lead, viewer, case_id):
    from cases.models import CaseMember
    from accounts.models import User

    CaseMember.objects.create(case_id=case_id, user=User.objects.get(email="viewer@example.com"))
    assert upload_statement(viewer, case_id).status_code == 403
    assert viewer.get(url(case_id)).status_code == 200  # may read
    assert Evidence.objects.count() == 0


def test_a_non_member_gets_not_found_from_every_evidence_endpoint(lead, other_lead, case_id):
    item = upload_statement(lead, case_id).json()
    for response in (
        other_lead.get(url(case_id)),
        other_lead.get(url(case_id, f"/{item['id']}")),
        other_lead.get(url(case_id, f"/{item['id']}/file")),
        other_lead.post(url(case_id, f"/{item['id']}/withdraw"), {"reason": "x"}, format="json"),
        other_lead.get(f"/api/cases/{case_id}/cameras"),
        upload_statement(other_lead, case_id, title="Sneaky"),
    ):
        assert response.status_code == 404


def test_closed_case_takes_no_new_evidence(lead, case_id):
    lead.patch(f"/api/cases/{case_id}", {"status": "closed"}, format="json")
    assert upload_statement(lead, case_id).status_code == 409


def test_withdraw_needs_a_reason_and_keeps_the_evidence(lead, case_id):
    item = upload_statement(lead, case_id).json()
    assert lead.post(url(case_id, f"/{item['id']}/withdraw"), {}, format="json").status_code == 400
    done = lead.post(url(case_id, f"/{item['id']}/withdraw"), {"reason": "Wrong case."}, format="json")
    assert done.status_code == 200 and done.json()["withdrawn"] is True
    assert lead.post(url(case_id, f"/{item['id']}/withdraw"), {"reason": "Again"}, format="json").status_code == 409
    listed = lead.get(url(case_id)).json()
    assert len(listed) == 1 and listed[0]["withdrawn"] is True  # withdrawn, not deleted
    assert ActivityLog.objects.filter(action="evidence.withdrawn", sentence__contains="Wrong case.").exists()


def test_investigator_can_upload_but_not_withdraw(lead, case_id):
    from accounts.models import User
    from cases.models import CaseMember

    investigator = make_user("inv@example.com", "Investigator")
    CaseMember.objects.create(case_id=case_id, user=investigator)
    client = signed_in_client("inv@example.com")
    item = upload_statement(client, case_id)
    assert item.status_code == 201
    refused = client.post(url(case_id, f"/{item.json()['id']}/withdraw"), {"reason": "x"}, format="json")
    assert refused.status_code == 403


def test_cameras_can_be_added_and_listed(lead, case_id):
    made = lead.post(
        f"/api/cases/{case_id}/cameras",
        {"name": "Parking, gate 2", "place": "Main Road", "clock_correction_seconds": -90},
        format="json",
    )
    assert made.status_code == 201
    listed = lead.get(f"/api/cases/{case_id}/cameras").json()
    assert listed[0]["clock_correction_seconds"] == -90
    bad = lead.post(f"/api/cases/{case_id}/cameras", {"name": "X", "latitude": 99}, format="json")
    assert bad.status_code == 400
