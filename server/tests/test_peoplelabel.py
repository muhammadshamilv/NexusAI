"""Describing people: the right answers used to measure the clothing reader and search by sentence."""
import pytest

from cases.models import Case, CaseMember
from conftest import CASE_BODY
from peoplelabel.models import PersonLabel
from test_correlation import at, make_evidence, make_obs


@pytest.fixture
def scene(lead):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    case = Case.objects.get(id=case_id)
    user = CaseMember.objects.get(case=case).user
    video = make_evidence(case, user, "video", "Gate camera")
    person = make_obs(video, "video", "person", {"upper_colour": "blue"}, start=at(22), end=at(22, 1))
    car = make_obs(video, "video", "car", {"colour": "blue"}, start=at(22), end=at(22, 1))
    return {"case_id": case_id, "person": person, "car": car}


def url(scene, tail=""):
    return f"/api/cases/{scene['case_id']}/people-labels{tail}"


GOOD = {"upper_type": "hoodie", "lower_type": "trousers", "carried": "backpack", "headwear": "none",
        "sentence": "Man in a blue hoodie with a black backpack"}


def test_only_people_are_offered_and_a_described_person_is_not_offered_again(lead, scene):
    item = lead.get(url(scene, "/next")).json()["item"]
    assert item["observation"]["id"] == str(scene["person"].id) and item["left"] == 1
    r = lead.post(url(scene), {"observation_id": str(scene["person"].id), **GOOD}, format="json")
    assert r.status_code == 201 and r.json()["described"] == 1 and r.json()["with_sentence"] == 1
    assert lead.get(url(scene, "/next")).json()["item"] is None


def test_a_car_cannot_be_described_as_a_person(lead, scene):
    r = lead.post(url(scene), {"observation_id": str(scene["car"].id), **GOOD}, format="json")
    assert r.status_code == 404


def test_answers_must_come_from_the_taxonomy(lead, scene):
    r = lead.post(url(scene), {"observation_id": str(scene["person"].id), **GOOD, "upper_type": "spacesuit"}, format="json")
    assert r.status_code == 400
    assert PersonLabel.objects.count() == 0


def test_a_sentence_is_optional_and_can_tell_is_counted(lead, scene):
    body = {**GOOD, "sentence": "", "upper_type": "unknown"}
    r = lead.post(url(scene), {"observation_id": str(scene["person"].id), **body}, format="json")
    assert r.json() == {"described": 1, "with_sentence": 0, "can_tell": 0}


def test_the_activity_log_never_holds_the_sentence(lead, scene):
    from activity.models import ActivityLog

    lead.post(url(scene), {"observation_id": str(scene["person"].id), **GOOD}, format="json")
    text = " ".join(e.sentence + e.action for e in ActivityLog.objects.all())
    assert "person.described" in text and "blue hoodie" not in text and "backpack" not in text


def test_export_writes_labels_and_a_picture_for_each_described_person(lead, scene, tmp_path, settings):
    import json

    import cv2
    import numpy as np
    from django.core.management import call_command

    from evidence.files import evidence_root

    settings.EVIDENCE_ROOT = tmp_path / "data" / "evidence"
    person = scene["person"]
    ev = person.evidence
    ev.kind, ev.file_path = "photo", "p/pic.png"
    ev.save()
    (evidence_root() / "p").mkdir(parents=True)
    cv2.imwrite(str(evidence_root() / "p/pic.png"), np.full((400, 200, 3), 110, np.uint8))
    person.box = {"x1": 40, "y1": 40, "x2": 160, "y2": 390, "width": 200, "height": 400}
    person.save()
    lead.post(url(scene), {"observation_id": str(person.id), **GOOD}, format="json")
    out = tmp_path / "people"
    call_command("export_people_labels", out=str(out))
    data = json.loads((out / "labels.json").read_text())
    assert len(data["rows"]) == 1 and data["rows"][0]["upper_type"] == "hoodie"
    assert (out / "crops" / data["rows"][0]["crop"]).exists()
    assert "pic.png" not in (out / "labels.json").read_text() and str(person.id) not in (out / "labels.json").read_text()
