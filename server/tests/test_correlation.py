"""Links between a statement and a camera or picture. The rules are tested one by one."""
from datetime import datetime, timedelta, timezone

import pytest

from correlation.finder import PER_GROUP, compare, find_links
from correlation.models import Link, LinkReview
from correlation.service import CorrelationService
from cases.models import Case, CaseMember
from evidence.models import Evidence
from observations.models import Observation
from processing.models import ProcessingRun
from conftest import CASE_BODY

IST = timezone(timedelta(hours=5, minutes=30))


def at(hour, minute=0):
    return datetime(2026, 1, 2, hour, minute, tzinfo=IST)


def attribute(value):
    return {"value": value, "confidence": 0.9}


def item(cls="person", source="text", evidence="e1", start=None, end=None, negated=False, uncertain=False,
         confidence=0.9, children=None, oid=None, **attributes):
    return {
        "id": oid or f"{source}-{cls}-{len(attributes)}-{id(attributes)}", "evidence_id": evidence,
        "evidence_title": evidence, "source": source, "object_class": cls,
        "attributes": {k: attribute(v) for k, v in attributes.items()},
        "starts_at": start, "ends_at": end or start, "confidence": confidence, "is_negated": negated,
        "is_uncertain": uncertain, "text_start": 0, "text_end": 4, "children": children or [],
    }


def said(**kw):
    return item(source="text", evidence="s1", **kw)


def seen(**kw):
    kw.setdefault("source", "video")
    kw.setdefault("evidence", "v1")
    return item(**kw)


def test_same_clothes_and_overlapping_times_is_strong():
    result = compare(said(upper_colour="blue", start=at(22, 0), end=at(22, 30)),
                     seen(upper_colour="blue", start=at(22, 10), end=at(22, 12)))
    assert result["strength"] == "strong"
    assert [r["code"] for r in result["reasons"]][:2] == ["upper_match", "time_closeness"]


def test_one_matching_colour_and_no_time_is_moderate():
    result = compare(said(upper_colour="blue"), seen(upper_colour="blue"))
    assert result["strength"] == "moderate"
    assert any(r["code"] == "time_unknown" for r in result["reasons"])  # said so, not hidden


def test_two_matching_colours_is_strong_even_without_times():
    a = said(upper_colour="blue", lower_colour="black")
    assert compare(a, seen(upper_colour="blue", lower_colour="black"))["strength"] == "strong"


def test_a_negated_description_never_makes_a_link():
    assert compare(said(upper_colour="blue", negated=True), seen(upper_colour="blue")) is None


def test_the_kind_of_thing_must_match():
    assert compare(said(cls="backpack", colour="black"), seen(cls="handbag", colour="black")) is None
    assert compare(said(cls="car", colour="white"), seen(cls="person", upper_colour="white")) is None


def test_a_link_needs_a_matching_description_and_time_alone_is_not_enough():
    same_time = dict(start=at(22), end=at(22, 5))
    assert compare(said(upper_colour="blue", **same_time), seen(upper_colour="red", **same_time)) is None
    assert compare(said(upper_colour="blue", **same_time), seen(**same_time)) is None  # nothing to compare


def test_unknown_and_mixed_colours_are_not_treated_as_a_mismatch():
    assert compare(said(upper_colour="blue"), seen(upper_colour="unknown")) is None
    assert compare(said(upper_colour="blue"), seen(upper_colour="mixed")) is None
    result = compare(said(upper_colour="blue", lower_colour="black"), seen(upper_colour="blue", lower_colour="mixed"))
    assert result["values"]["attributes_compared"] == 1  # the mixed one was left out, not counted against


def test_a_mismatch_is_shown_and_caps_the_link_at_weak():
    result = compare(said(upper_colour="blue", lower_colour="black"), seen(upper_colour="blue", lower_colour="white"))
    assert result["strength"] == "weak"
    clash = [r for r in result["reasons"] if r["kind"] == "conflict"]
    assert clash and "differs" in clash[0]["text"] and "black" in clash[0]["text"] and "white" in clash[0]["text"]


def test_far_apart_times_make_a_weak_link_and_say_so():
    result = compare(said(upper_colour="blue", start=at(16, 26)), seen(upper_colour="blue", start=at(22, 34)))
    assert result["strength"] == "weak"
    assert any(r["code"] == "time_closeness" and r["kind"] == "conflict" for r in result["reasons"])


def test_a_witness_who_was_not_sure_never_gives_a_strong_link():
    a = said(upper_colour="blue", lower_colour="black", uncertain=True)
    result = compare(a, seen(upper_colour="blue", lower_colour="black"))
    assert result["strength"] == "moderate"
    assert any(r["code"] == "witness_uncertain" for r in result["reasons"])


def test_a_carried_bag_is_compared_with_the_bags_seen_with_that_person():
    bag = seen(cls="backpack", colour="black", oid="bag1")
    person = seen(upper_colour="blue", children=[bag], oid="p1")
    result = compare(said(carried_colour="black"), person)
    assert result is not None and result["values"]["carried_match"] == 1
    other = seen(upper_colour="blue", children=[seen(cls="backpack", colour="red")])
    assert compare(said(carried_colour="black"), other) is None  # the only evidence says red: a mismatch, no link
    assert compare(said(carried_colour="black"), seen(upper_colour="blue")) is None  # no bag seen: nothing to compare


def test_reason_weights_add_up_to_the_score_and_every_support_has_a_pointer():
    cases = [
        (said(upper_colour="blue", lower_colour="black", start=at(22), end=at(22, 30)),
         seen(upper_colour="blue", lower_colour="black", start=at(22, 5), confidence=0.8)),
        (said(upper_colour="blue"), seen(upper_colour="blue", confidence=0.4)),
        (said(upper_colour="blue", start=at(22)), seen(upper_colour="blue", start=at(22, 20))),
    ]
    for a, b in cases:
        result = compare(a, b)
        assert sum(r["weight"] for r in result["reasons"]) == pytest.approx(result["score"], abs=1e-3)
        assert all(r["pointer"] for r in result["reasons"] if r["kind"] == "support")


def test_only_the_best_few_links_are_kept_for_each_statement_item_and_evidence():
    many = [seen(upper_colour="blue", oid=f"v{i}", confidence=0.5 + i / 100) for i in range(12)]
    found = find_links([said(upper_colour="blue")], many)
    assert len(found) == PER_GROUP
    assert found[0]["b"]["confidence"] > found[-1]["b"]["confidence"]


# ---- with the database ---------------------------------------------------------------------------

def make_evidence(case, user, kind, title, text="", recorded_at=None):
    return Evidence.objects.create(
        case=case, kind=kind, title=title, text=text, sha256=f"{title}{kind}".ljust(64, "0")[:64], size_bytes=1,
        status="ready", uploaded_by=user, recorded_at=recorded_at,
    )


def make_obs(evidence, source, cls, attrs, start=None, end=None, parent=None, **kw):
    run = ProcessingRun.objects.create(evidence=evidence)
    return Observation.objects.create(
        case=evidence.case, evidence=evidence, run=run, source=source, object_class=cls,
        attributes={k: attribute(v) for k, v in attrs.items()}, confidence=kw.pop("confidence", 0.9),
        starts_at=start, ends_at=end or start, parent=parent, **kw,
    )


@pytest.fixture
def story(lead):
    """A case with one statement ("a blue hoodie") and one video with a blue-top person and a red-top person."""
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    case = Case.objects.get(id=case_id)
    user = CaseMember.objects.get(case=case).user
    statement = make_evidence(case, user, "statement", "Witness account", text="He wore a blue hoodie.")
    video = make_evidence(case, user, "video", "Gate camera")
    said_obs = make_obs(statement, "text", "person", {"upper_colour": "blue"}, text_start=10, text_end=21)
    blue = make_obs(video, "video", "person", {"upper_colour": "blue", "direction": "left to right"}, start=at(22), end=at(22, 1))
    red = make_obs(video, "video", "person", {"upper_colour": "red"}, start=at(22), end=at(22, 1))
    return {"case": case, "case_id": case_id, "user": user, "statement": statement, "video": video,
            "said": said_obs, "blue": blue, "red": red}


def test_finding_links_in_a_case_links_the_right_track_only(lead, story):
    assert CorrelationService.refresh(story["case_id"]) == 1
    link = Link.objects.get()
    assert link.observation_a_id == story["said"].id and link.observation_b_id == story["blue"].id
    assert link.labels["a"]["text"] == "blue hoodie" and "top blue" in link.labels["b"]["summary"]


def test_running_it_twice_gives_the_same_links(lead, story):
    CorrelationService.refresh(story["case_id"])
    CorrelationService.refresh(story["case_id"])
    assert Link.objects.count() == 1


def test_the_api_lists_links_with_reasons_and_a_word_for_strength(lead, story):
    CorrelationService.refresh(story["case_id"])
    [link] = lead.get(f"/api/cases/{story['case_id']}/links").json()
    assert link["strength"] in {"strong", "moderate", "weak"} and link["decision"] is None
    assert link["reasons"][0]["text"].startswith("Top colour")
    assert "score" in link and not any("%" in r["text"] for r in link["reasons"])


def test_accepting_and_rejecting_keeps_history_and_the_newest_counts(lead, story):
    CorrelationService.refresh(story["case_id"])
    link_id = Link.objects.get().id
    url = f"/api/cases/{story['case_id']}/links/{link_id}/review"
    assert lead.post(url, {"decision": "relevant", "note": "looks right"}, format="json").json()["decision"] == "relevant"
    second = lead.post(url, {"decision": "irrelevant"}, format="json").json()
    assert second["decision"] == "irrelevant" and second["decision_count"] == 2
    assert LinkReview.objects.count() == 2  # added, never edited


def test_a_viewer_can_see_links_but_not_decide(viewer, lead, story):
    from conftest import make_user, signed_in_client

    CorrelationService.refresh(story["case_id"])
    member = make_user("v9@example.com", "Viewer")
    CaseMember.objects.create(case=story["case"], user=member)
    v = signed_in_client("v9@example.com")
    assert v.get(f"/api/cases/{story['case_id']}/links").status_code == 200
    link_id = Link.objects.get().id
    assert v.post(f"/api/cases/{story['case_id']}/links/{link_id}/review", {"decision": "relevant"}, format="json").status_code == 403


def test_a_non_member_gets_not_found(other_lead, story):
    assert other_lead.get(f"/api/cases/{story['case_id']}/links").status_code == 404


def test_a_closed_case_cannot_be_reviewed(lead, story):
    CorrelationService.refresh(story["case_id"])
    link_id = Link.objects.get().id
    lead.patch(f"/api/cases/{story['case_id']}", {"status": "closed"}, format="json")
    refused = lead.post(f"/api/cases/{story['case_id']}/links/{link_id}/review", {"decision": "relevant"}, format="json")
    assert refused.status_code == 409


def test_withdrawn_evidence_leaves_the_links(lead, story):
    CorrelationService.refresh(story["case_id"])
    Evidence.objects.filter(id=story["video"].id).update(withdrawn_at=at(23), withdraw_reason="wrong camera")
    assert lead.get(f"/api/cases/{story['case_id']}/links").json() == []


def test_a_decided_link_survives_the_evidence_being_read_again_and_asks_for_another_look(lead, story):
    CorrelationService.refresh(story["case_id"])
    link = Link.objects.get()
    lead.post(f"/api/cases/{story['case_id']}/links/{link.id}/review", {"decision": "relevant"}, format="json")
    Observation.objects.filter(evidence=story["video"]).delete()  # what "Read again" does
    CorrelationService.refresh(story["case_id"])
    link.refresh_from_db()
    assert link.needs_review and link.observation_b_id is None and link.reviews.count() == 1


def test_an_undecided_link_simply_goes_when_its_observation_goes(lead, story):
    CorrelationService.refresh(story["case_id"])
    Observation.objects.filter(evidence=story["video"]).delete()
    CorrelationService.refresh(story["case_id"])
    assert Link.objects.count() == 0


def test_refresh_endpoint_and_the_activity_log_never_contain_statement_words(lead, story):
    from activity.models import ActivityLog

    response = lead.post(f"/api/cases/{story['case_id']}/links/refresh")
    assert response.status_code == 200 and len(response.json()) == 1
    link_id = Link.objects.get().id
    lead.post(f"/api/cases/{story['case_id']}/links/{link_id}/review", {"decision": "relevant"}, format="json")
    sentences = " ".join(ActivityLog.objects.values_list("sentence", flat=True))
    assert "hoodie" not in sentences and "blue" not in sentences


def test_two_statements_are_never_linked_to_each_other(lead, story):
    other = make_evidence(story["case"], story["user"], "statement", "Second account", text="blue hoodie")
    make_obs(other, "text", "person", {"upper_colour": "blue"}, text_start=0, text_end=11)
    CorrelationService.refresh(story["case_id"])
    assert not Link.objects.filter(evidence_b=other).exists() and not Link.objects.filter(evidence_a=other, evidence_b=story["statement"]).exists()


def test_reading_evidence_finds_links_on_its_own(lead, monkeypatch):
    """The whole path: a statement and a picture are read, and the link appears without anyone asking."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from processing import inference
    from processing.mutation import ProcessingMutationService
    from test_processing import PNG

    spans = [
        {"tag": "COLOUR", "text": "blue", "start": 0, "end": 4, "confidence": 0.95},
        {"tag": "CLOTHING", "text": "hoodie", "start": 5, "end": 11, "confidence": 0.95},
    ]
    monkeypatch.setattr(inference, "read_statement", lambda text: spans)
    blue = {"upper_colour": {"value": "blue", "confidence": 0.8}}
    monkeypatch.setattr(inference, "detect_picture", lambda path: {"width": 64, "height": 64, "detections": [
        {"object_class": "person", "confidence": 0.9, "box": [1, 1, 30, 60], "on_person": False, "colours": blue}]})
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    statement = lead.post(f"/api/cases/{case_id}/evidence", {"kind": "statement", "title": "S", "text": "blue hoodie", "witness_label": "Witness 1"}, format="json").json()
    picture = lead.post(f"/api/cases/{case_id}/evidence", {"kind": "image", "title": "Gate photo", "file": SimpleUploadedFile("a.png", PNG)}, format="multipart").json()
    ProcessingMutationService.process(statement["id"])
    assert Link.objects.count() == 0  # nothing to compare yet
    ProcessingMutationService.process(picture["id"])
    [link] = lead.get(f"/api/cases/{case_id}/links").json()
    assert link["labels"]["a"]["text"] == "blue hoodie" and link["labels"]["b"]["kind"] == "image"


def test_white_and_grey_are_a_close_match_not_a_clash():
    result = compare(said(upper_colour="white"), seen(upper_colour="grey"))
    assert result is not None and result["strength"] == "moderate"
    [reason] = [r for r in result["reasons"] if r["code"] == "upper_match"]
    assert reason["kind"] == "support" and "easy to confuse" in reason["text"]
    assert result["values"]["upper_match"] == 0.5
    assert abs(sum(r["weight"] for r in result["reasons"]) - result["score"]) < 1e-3  # weights still add up


def test_black_and_grey_are_close_but_black_and_white_still_clash():
    assert compare(said(lower_colour="black"), seen(lower_colour="grey")) is not None
    assert compare(said(lower_colour="black"), seen(lower_colour="white")) is None  # a real difference, no match at all


def test_a_close_match_is_never_strong_even_when_times_agree():
    result = compare(said(upper_colour="white", start=at(22, 0), end=at(22, 30)),
                     seen(upper_colour="grey", start=at(22, 10), end=at(22, 12)))
    assert result["strength"] == "moderate"


def test_a_close_colour_next_to_a_real_clash_is_still_weak():
    result = compare(said(upper_colour="white", lower_colour="blue"), seen(upper_colour="grey", lower_colour="red"))
    assert result["strength"] == "weak"
    assert {r["kind"] for r in result["reasons"] if r["code"] in {"upper_match", "lower_match"}} == {"support", "conflict"}


def test_an_exact_match_plus_a_close_one_is_moderate_not_strong():
    result = compare(said(upper_colour="blue", lower_colour="black"), seen(upper_colour="blue", lower_colour="grey"))
    assert result["strength"] == "moderate"


# ---------------- the trained ranker (M5) ----------------
import json  # noqa: E402
from pathlib import Path  # noqa: E402

from correlation import ranker as ranker_module  # noqa: E402

DATA = Path(__file__).parent / "data"


def tiny_ranker():
    return ranker_module.Ranker((DATA / "tiny_ranker.txt").read_text(), "a" * 64)


def test_the_ranker_reader_gives_the_same_numbers_as_the_real_lightgbm():
    """tiny_ranker_expected.json was made by LightGBM itself. Empty values and zeros are included."""
    expected = json.loads((DATA / "tiny_ranker_expected.json").read_text())
    ranker = tiny_ranker()
    for row, want in zip(expected["rows"], expected["expected"]):
        got = ranker.score([float("nan") if v is None else v for v in row])
        assert got == pytest.approx(want, abs=1e-9)


def test_a_missing_or_wrong_file_means_the_baseline_is_used(tmp_path):
    assert ranker_module.load(tmp_path / "nothing.txt") is None
    bad = tmp_path / "bad.txt"
    bad.write_text("this is not a model")
    assert ranker_module.load(bad) is None
    wrong = tmp_path / "wrong.txt"
    wrong.write_text((DATA / "tiny_ranker.txt").read_text().replace("objective=lambdarank", "objective=binary"))
    assert ranker_module.load(wrong) is None


def test_the_links_tab_values_become_the_16_numbers_m5_expects():
    result = compare(said(upper_colour="blue", start=at(22, 0), end=at(22, 30)), seen(upper_colour="blue", start=at(22, 10), end=at(22, 12)))
    row = ranker_module.row_from_values(result["values"])
    named = dict(zip(ranker_module.FEATURES, row))
    assert len(row) == 16 and named["upper_match"] == 1 and named["time_closeness"] == 1 and named["class_match"] == 1
    assert named["place_closeness"] != named["place_closeness"]  # NaN: not known, so left empty, not guessed


def test_the_ranker_orders_inside_a_strength_and_never_changes_the_strength_or_reasons():
    statement = [said(upper_colour="blue", oid="s")]
    others = [seen(upper_colour="blue", oid=f"v{i}", confidence=0.5 + i / 10) for i in range(4)]

    class Prefers:  # prefers the LOWEST detection confidence: the opposite of the baseline
        def score_values(self, values):
            return -values["detection_confidence"]

    plain = find_links(statement, others)
    trained = find_links(statement, others, Prefers())
    assert [l["b"]["id"] for l in plain] == ["v3", "v2", "v1", "v0"]
    assert [l["b"]["id"] for l in trained] == ["v0", "v1", "v2", "v3"]
    assert {l["strength"] for l in plain} == {l["strength"] for l in trained}
    assert [l["reasons"] for l in plain if l["b"]["id"] == "v1"] == [l["reasons"] for l in trained if l["b"]["id"] == "v1"]
    assert all("m5_score" in l["values"] for l in trained) and all("m5_score" not in l["values"] for l in plain)


def test_the_site_uses_the_trained_ranker_when_the_file_is_there_and_says_so(lead, story, settings):
    settings.LINK_RANKER_FILE = str(DATA / "tiny_ranker.txt")
    CorrelationService.refresh(story["case_id"])
    [link] = lead.get(f"/api/cases/{story['case_id']}/links").json()
    assert link["model_version"].startswith("m5-lightgbm ") and "m5_score" not in link  # the number is shown as rank_score
    assert link["strength"] in {"strong", "moderate", "weak"} and link["reasons"][0]["text"].startswith("Top colour")
    settings.LINK_RANKER_FILE = ""
    CorrelationService.refresh(story["case_id"])
    [link] = lead.get(f"/api/cases/{story['case_id']}/links").json()
    assert link["model_version"] == "baseline-1"


def test_the_ranker_never_puts_a_look_alike_colour_above_an_exact_one():
    statement = [said(cls="car", colour="white", oid="s")]
    others = [seen(cls="car", colour="grey", oid="grey", confidence=0.9), seen(cls="car", colour="white", oid="white", confidence=0.6)]

    class LikesGrey:  # a ranker that wrongly prefers the grey car
        def score_values(self, values):
            return values["detection_confidence"]

    assert [l["b"]["id"] for l in find_links(statement, others, LikesGrey())] == ["white", "grey"]


# ---- night and infrared video: no readable colour (rule 8) ----

def test_a_night_video_gives_a_weak_link_from_kind_and_time_only():
    when = dict(start=at(22, 0), end=at(22, 30))
    night = seen(upper_colour="unknown", start=at(22, 10), end=at(22, 12))
    assert compare(said(upper_colour="blue", **when), night) is None  # search and the plain rule never do this
    result = compare(said(upper_colour="blue", **when), night, unreadable_links=True)
    assert result["strength"] == "weak"
    codes = [r["code"] for r in result["reasons"]]
    assert "colour_unreadable" in codes and "time_closeness" in codes
    assert result["values"]["attributes_compared"] == 0
    assert result["score"] < 0.3  # it never ranks above a real match


def test_the_night_rule_needs_agreeing_times_the_same_kind_and_a_colour_said():
    said_blue = said(upper_colour="blue", start=at(22, 0), end=at(22, 30))
    far = seen(upper_colour="unknown", start=at(18, 0), end=at(18, 1))
    assert compare(said_blue, far, unreadable_links=True) is None  # times far apart
    assert compare(said(upper_colour="blue"), seen(upper_colour="unknown", start=at(22)), unreadable_links=True) is None  # no time said
    assert compare(said(cls="car", colour="black", start=at(22, 0), end=at(22, 30)),
                   seen(upper_colour="unknown", start=at(22, 10)), unreadable_links=True) is None  # a car is not a person
    assert compare(said(start=at(22, 0), end=at(22, 30)), seen(upper_colour="unknown", start=at(22, 10)), unreadable_links=True) is None  # nothing said to check
    assert compare(said_blue, seen(upper_colour="mixed", start=at(22, 10)), unreadable_links=True) is None  # mixed is a reading, not "cannot read"
    assert compare(said_blue, seen(start=at(22, 10)), unreadable_links=True) is None  # no reading at all


def test_a_real_colour_still_beats_an_unreadable_one():
    when = dict(start=at(22, 0), end=at(22, 30))
    links = find_links([said(upper_colour="blue", **when)], [
        seen(oid="dark", upper_colour="unknown", start=at(22, 10)),
        seen(oid="blue", upper_colour="blue", start=at(22, 10)),
    ])
    assert [l["b"]["id"] for l in links][0] == "blue" and {l["b"]["id"] for l in links} == {"blue", "dark"}
    assert next(l for l in links if l["b"]["id"] == "dark")["strength"] == "weak"


def test_a_night_video_person_is_suggested_as_a_weak_link_through_the_whole_chain(lead, story):
    Observation.objects.filter(id__in=[story["blue"].id, story["red"].id]).delete()
    night = make_evidence(story["case"], story["user"], "video", "Night camera")
    make_obs(night, "video", "person", {"upper_colour": "unknown"}, start=at(22, 5), end=at(22, 6))
    story["said"].starts_at, story["said"].ends_at = at(22), at(22, 30)
    story["said"].save()
    assert CorrelationService.refresh(story["case_id"]) == 1
    link = Link.objects.get()
    assert link.strength == "weak" and link.labels["b"]["title"] == "Night camera"
    assert any(r["code"] == "colour_unreadable" for r in link.reasons)
    body = lead.get(f"/api/cases/{story['case_id']}/links").json()
    assert [l["strength"] for l in body] == ["weak"]
