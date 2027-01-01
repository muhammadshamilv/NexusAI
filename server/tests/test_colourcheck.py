"""Checking the colour reader: a person says right or wrong, and the numbers come from those answers."""
import pytest

from colourcheck.models import ColourCheck
from cases.models import CaseMember
from conftest import CASE_BODY, make_user, signed_in_client
from test_correlation import at, make_evidence, make_obs
from cases.models import Case


@pytest.fixture
def scene(lead):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    case = Case.objects.get(id=case_id)
    user = CaseMember.objects.get(case=case).user
    video = make_evidence(case, user, "video", "Gate camera")
    person = make_obs(video, "video", "person", {"upper_colour": "blue", "lower_colour": "black"}, start=at(22), end=at(22, 1))
    car = make_obs(video, "video", "car", {"colour": "unknown"}, start=at(22), end=at(22, 1))
    return {"case_id": case_id, "case": case, "person": person, "car": car}


def url(scene, tail=""):
    return f"/api/cases/{scene['case_id']}/colour-checks{tail}"


def test_next_offers_only_real_colours_never_unknown(lead, scene):
    seen = set()
    for _ in range(30):
        item = lead.get(url(scene, "/next")).json()["item"]
        seen.add((item["observation"]["id"], item["part"]))
    assert seen == {(str(scene["person"].id), "upper_colour"), (str(scene["person"].id), "lower_colour")}


def test_a_checked_colour_is_not_offered_again_and_the_list_ends(lead, scene):
    for part in ("upper_colour", "lower_colour"):
        r = lead.post(url(scene), {"observation_id": str(scene["person"].id), "part": part, "verdict": "right"}, format="json")
        assert r.status_code == 201
    assert lead.get(url(scene, "/next")).json()["item"] is None


def test_summary_counts_right_and_wrong_and_the_common_mistake(lead, scene):
    oid = str(scene["person"].id)
    lead.post(url(scene), {"observation_id": oid, "part": "upper_colour", "verdict": "right"}, format="json")
    body = lead.post(url(scene), {"observation_id": oid, "part": "lower_colour", "verdict": "wrong", "correct_value": "brown"}, format="json").json()
    assert body["all"] == {"checked": 2, "right": 1, "wrong": 1}
    assert body["by_part"]["lower_colour"] == {"checked": 1, "right": 0, "wrong": 1}
    assert body["by_read_colour"]["black"]["wrong"] == 1
    assert body["common_mistakes"] == [{"read": "black", "really": "brown", "count": 1}]


def test_wrong_needs_the_real_colour(lead, scene):
    r = lead.post(url(scene), {"observation_id": str(scene["person"].id), "part": "upper_colour", "verdict": "wrong"}, format="json")
    assert r.status_code == 400 and ColourCheck.objects.count() == 0


def test_cant_tell_is_kept_but_not_counted(lead, scene):
    body = lead.post(url(scene), {"observation_id": str(scene["person"].id), "part": "upper_colour", "verdict": "unclear"}, format="json").json()
    assert body["all"]["checked"] == 0 and body["unclear"] == 1


def test_checking_again_replaces_the_answer_but_keeps_history(lead, scene):
    oid = str(scene["person"].id)
    lead.post(url(scene), {"observation_id": oid, "part": "upper_colour", "verdict": "wrong", "correct_value": "grey"}, format="json")
    body = lead.post(url(scene), {"observation_id": oid, "part": "upper_colour", "verdict": "right"}, format="json").json()
    assert body["all"] == {"checked": 1, "right": 1, "wrong": 0}
    assert ColourCheck.objects.count() == 2


def test_a_check_survives_reading_the_evidence_again(lead, scene):
    lead.post(url(scene), {"observation_id": str(scene["person"].id), "part": "upper_colour", "verdict": "right"}, format="json")
    scene["person"].delete()
    assert lead.get(url(scene, "/summary")).json()["all"]["checked"] == 1


def test_viewer_can_look_but_not_check_and_outsider_gets_404(lead, other_lead, scene):
    member = make_user("v7@example.com", "Viewer")
    CaseMember.objects.create(case=scene["case"], user=member)
    v = signed_in_client("v7@example.com")
    assert v.get(url(scene, "/summary")).status_code == 200
    assert v.post(url(scene), {"observation_id": str(scene["person"].id), "part": "upper_colour", "verdict": "right"}, format="json").status_code == 403
    assert other_lead.get(url(scene, "/summary")).status_code == 404


def test_activity_log_never_holds_colours(lead, scene):
    from activity.models import ActivityLog

    lead.post(url(scene), {"observation_id": str(scene["person"].id), "part": "upper_colour", "verdict": "right"}, format="json")
    sentence = ActivityLog.objects.filter(action="colour.checked").get().sentence
    assert "blue" not in sentence and "black" not in sentence


# ---- what people check flows into the links ----
from correlation.models import Link  # noqa: E402


@pytest.fixture
def story(lead):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    case = Case.objects.get(id=case_id)
    user = CaseMember.objects.get(case=case).user
    statement = make_evidence(case, user, "statement", "Witness account", text="He wore a blue hoodie.")
    video = make_evidence(case, user, "video", "Gate camera")
    make_obs(statement, "text", "person", {"upper_colour": "blue"}, text_start=10, text_end=21)
    # the computer misread this person's blue top as red
    person = make_obs(video, "video", "person", {"upper_colour": "red"}, start=at(22), end=at(22, 1))
    return {"case_id": case_id, "person": person}


def check(lead, story, verdict, correct=""):
    return lead.post(f"/api/cases/{story['case_id']}/colour-checks",
                     {"observation_id": str(story["person"].id), "part": "upper_colour", "verdict": verdict, "correct_value": correct},
                     format="json")


def test_a_misread_colour_makes_no_link_until_a_person_corrects_it(lead, story):
    assert Link.objects.count() == 0
    assert check(lead, story, "wrong", "blue").status_code == 201
    link = Link.objects.get()  # created right away, nobody pressed "find links again"
    assert "a person checked this video colour" in link.reasons[0]["text"]


def test_the_observation_list_shows_the_checked_colour_and_the_database_keeps_the_computers(lead, story):
    check(lead, story, "wrong", "blue")
    [row] = [o for o in lead.get(f"/api/cases/{story['case_id']}/observations").json() if o["source"] == "video"]
    assert row["attributes"]["upper_colour"]["value"] == "blue" and row["attributes"]["upper_colour"]["checked"] is True
    story["person"].refresh_from_db()
    assert story["person"].attributes["upper_colour"]["value"] == "red"  # the original reading is never overwritten


def test_a_right_check_keeps_the_colour_and_marks_it_checked(lead, story):
    story["person"].attributes["upper_colour"] = {"value": "blue", "confidence": 0.5}
    story["person"].save()
    check(lead, story, "right")
    assert "a person checked" in Link.objects.get().reasons[0]["text"]


def test_a_later_cant_tell_goes_back_to_the_computers_reading(lead, story):
    check(lead, story, "wrong", "blue")
    assert Link.objects.count() == 1
    check(lead, story, "unclear")
    assert Link.objects.count() == 0  # the red reading is used again, so there is nothing to match


def test_a_failing_link_refresh_never_loses_the_check(lead, story, monkeypatch):
    monkeypatch.setattr("colourcheck.mutation.CorrelationService.refresh", lambda *_: 1 / 0)
    assert check(lead, story, "wrong", "blue").status_code == 201
    assert ColourCheck.objects.count() == 1


# ---- checks survive "Read again" ----
from colourcheck.mutation import ColourCheckMutationService  # noqa: E402


def box_at(x1, start):
    return {"width": 1000, "height": 500, "video_start": start, "video_end": start + 3,
            "samples": [[start + 1, x1, 100, x1 + 100, 300]]}


def test_a_check_finds_its_item_again_after_the_evidence_is_read_again(lead, story):
    story["person"].box = box_at(100, 10.0)
    story["person"].save()
    check(lead, story, "wrong", "blue")
    evidence, run = story["person"].evidence, story["person"].run
    story["person"].delete()  # what "Read again" does: the old observations are replaced
    assert ColourCheck.objects.get().observation is None
    same = make_obs(evidence, "video", "person", {"upper_colour": "red"}, start=at(22), end=at(22, 1), box=box_at(105, 10.2))
    elsewhere = make_obs(evidence, "video", "person", {"upper_colour": "red"}, start=at(22), end=at(22, 1), box=box_at(700, 10.2))
    assert ColourCheckMutationService.reattach(evidence.id) == 1
    assert ColourCheck.objects.get().observation_id == same.id  # the person at the same place, not the other one
    assert elsewhere.id != same.id


def test_reattach_does_nothing_when_nothing_is_at_that_place(lead, story):
    story["person"].box = box_at(100, 10.0)
    story["person"].save()
    check(lead, story, "wrong", "blue")
    evidence = story["person"].evidence
    story["person"].delete()
    make_obs(evidence, "video", "person", {"upper_colour": "red"}, start=at(22), end=at(22, 1), box=box_at(700, 40.0))
    assert ColourCheckMutationService.reattach(evidence.id) == 0
    assert ColourCheck.objects.get().observation is None  # still counted in the accuracy, just not attached


def test_the_accuracy_count_does_not_change_when_an_item_is_lost(lead, story):
    check(lead, story, "wrong", "blue")
    story["person"].delete()
    assert lead.get(f"/api/cases/{story['case_id']}/colour-checks/summary").json()["all"] == {"checked": 1, "right": 0, "wrong": 1}


def test_export_writes_numbers_only_for_checked_pictures(lead, scene, tmp_path, settings):
    import json

    import cv2
    import numpy as np
    from django.core.management import call_command

    from evidence.files import evidence_root

    settings.EVIDENCE_ROOT = tmp_path / "data" / "evidence"
    case, person = scene["case"], scene["person"]
    ev = person.evidence
    ev.kind, ev.file_path = "photo", "p/pic.png"
    ev.save()
    frame = np.full((400, 200, 3), 110, np.uint8)
    frame[60:200, 50:150] = (200, 60, 30)  # a blue top
    (evidence_root() / "p").mkdir(parents=True)
    cv2.imwrite(str(evidence_root() / "p/pic.png"), frame)
    person.box = {"x1": 40, "y1": 40, "x2": 160, "y2": 390, "width": 200, "height": 400}
    person.save()
    lead.post(url(scene), {"observation_id": str(person.id), "part": "upper_colour", "verdict": "right"}, format="json")
    lead.post(url(scene), {"observation_id": str(person.id), "part": "lower_colour", "verdict": "unclear"}, format="json")
    out = tmp_path / "f.json"
    call_command("export_colour_features", out=str(out))
    data = json.loads(out.read_text())
    assert len(data["rows"]) == 1
    row = data["rows"][0]
    assert row["label"] == "blue" and len(row["shares"]) == 11
    assert len(row["wb_mean"]["shares"]) == 11 and len(row["wb_median"]["shares"]) == 11
    assert "pic.png" not in out.read_text() and str(person.id) not in out.read_text()
