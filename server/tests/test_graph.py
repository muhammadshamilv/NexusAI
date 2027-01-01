"""The graph is a picture of the records, so every dot and line is checked against them."""
from datetime import timedelta

from django.utils import timezone

from correlation.models import Link
from correlation.service import CorrelationService
from test_correlation import at, make_evidence, make_obs, story  # noqa: F401  (story is a fixture)


def graph(client, story):
    return client.get(f"/api/cases/{story['case_id']}/graph").json()


def lines(body, kind):
    return [e for e in body["edges"] if e["kind"] == kind]


def test_the_path_from_statement_to_video_is_there(lead, story):
    CorrelationService.refresh(story["case_id"])
    body = graph(lead, story)
    said, blue = f"o:{story['said'].id}", f"o:{story['blue'].id}"
    assert {n["id"] for n in body["nodes"]} >= {said, blue, f"e:{story['statement'].id}", f"e:{story['video'].id}"}
    assert any(e["source"] == f"e:{story['statement'].id}" and e["target"] == said for e in lines(body, "described"))
    assert any(e["source"] == blue and e["target"] == f"e:{story['video'].id}" for e in lines(body, "seen_on"))
    [support] = lines(body, "supports")
    assert (support["source"], support["target"], support["state"]) == (said, blue, "suggested")
    assert support["evidence_id"] == str(story["video"].id) and support["link_id"]
    assert support["reasons"] and support["reasons"][0].startswith("Top colour")


def test_accepting_makes_the_line_confirmed_and_rejecting_removes_it(lead, story):
    CorrelationService.refresh(story["case_id"])
    link = Link.objects.get()
    url = f"/api/cases/{story['case_id']}/links/{link.id}/review"
    lead.post(url, {"decision": "relevant"}, format="json")
    assert lines(graph(lead, story), "supports")[0]["state"] == "confirmed"
    lead.post(url, {"decision": "irrelevant"}, format="json")
    assert lines(graph(lead, story), "supports") == []


def test_every_line_has_two_dots_and_the_evidence_behind_it(lead, story):
    CorrelationService.refresh(story["case_id"])
    body = graph(lead, story)
    ids = {n["id"] for n in body["nodes"]}
    assert body["edges"]
    for e in body["edges"]:
        assert e["source"] in ids and e["target"] in ids and e["evidence_id"]


def test_a_bag_held_by_a_person_is_carried_and_clothes_are_worn(lead, story):
    bag = make_obs(story["video"], "video", "backpack", {"colour": "black"}, start=at(22), end=at(22, 1), parent=story["blue"])
    body = graph(lead, story)
    assert any(e["source"] == f"o:{story['blue'].id}" and e["target"] == f"o:{bag.id}" for e in lines(body, "carrying"))
    assert any(e["source"] == f"o:{story['blue'].id}" for e in lines(body, "wearing"))
    assert any(n["id"].startswith("d:") for n in body["nodes"])


def test_withdrawn_or_unread_evidence_is_not_drawn(lead, story):
    story["video"].withdrawn_at, story["video"].withdraw_reason = timezone.now(), "Wrong case"
    story["video"].save()
    body = graph(lead, story)
    assert not any(n["id"].endswith(str(story["blue"].id)) for n in body["nodes"])
    assert all(n["type"] in {"evidence", "description"} for n in body["nodes"])


def test_only_150_dots_are_shown_linked_ones_first_and_the_rest_counted(lead, story):
    CorrelationService.refresh(story["case_id"])
    for i in range(160):  # every one at a different minute, so none is joined with another
        make_obs(story["video"], "video", "person", {"upper_colour": "green"}, start=at(0) + timedelta(minutes=i), end=at(0) + timedelta(minutes=i, seconds=30))
    body = graph(lead, story)
    assert len(body["nodes"]) == 150 and body["left_out"] > 0
    assert f"o:{story['said'].id}" in {n["id"] for n in body["nodes"]}
    assert lines(body, "supports")  # the linked pair survived the cut
    ids = {n["id"] for n in body["nodes"]}
    assert all(e["source"] in ids and e["target"] in ids for e in body["edges"])


def test_who_can_see_it(lead, story, viewer, other_lead, client):
    assert other_lead.get(f"/api/cases/{story['case_id']}/graph").status_code == 404
    assert client.get(f"/api/cases/{story['case_id']}/graph").status_code in (401, 403)


def test_many_identical_unlinked_things_become_one_box_with_a_count(lead, story):
    CorrelationService.refresh(story["case_id"])
    for _ in range(40):
        make_obs(story["video"], "video", "car", {"colour": "white"}, start=at(22, 34), end=at(22, 35))
    body = graph(lead, story)
    [cars] = [n for n in body["nodes"] if n["type"] == "vehicle"]
    assert cars["label"].endswith("×40")
    assert len([e for e in lines(body, "seen_on") if e["source"] == cars["id"]]) == 1  # one line, not forty
    assert f"o:{story['blue'].id}" in {n["id"] for n in body["nodes"]}  # the linked person keeps their own box


def test_no_line_is_listed_twice(lead, story):
    make_obs(story["video"], "video", "person", {"upper_colour": "green"}, start=at(23), end=at(23, 1))
    body = graph(lead, story)
    ids = [e["id"] for e in body["edges"]]
    assert len(ids) == len(set(ids))
    assert len(lines(body, "near")) <= 1
