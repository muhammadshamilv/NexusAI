"""Similar cases: the scoring rules, what goes into a fingerprint, and what a person who is not a member may see."""
import json

import pytest
from django.utils import timezone

from cases.models import Case, CaseMember
from conftest import make_user
from correlation.models import Link, LinkReview
from correlation.service import CorrelationService
from similarity.models import CaseFingerprint
from similarity.score import HAND_WEIGHTS, load_weights, points, similarities
from similarity.service import SimilarityService, place_type
from test_correlation import story  # noqa: F401  (story is a fixture)

BASE = {"clothing": [], "actions": [], "category": "theft", "vehicle_type": None, "vehicle_colour": None,
        "part_of_day": "night", "place_type": "shop"}


def fp(**kw):
    return {**BASE, **kw}


def test_identical_cases_score_100_and_the_points_add_up_to_the_score():
    a = fp(clothing=["upper_colour=blue"], vehicle_type="car", vehicle_colour="white")
    score, each = points(similarities(a, a), HAND_WEIGHTS)
    assert round(score) == 100 and sum(each) == pytest.approx(score)


def test_an_unknown_value_adds_nothing_and_never_counts_as_a_match():
    a, b = fp(), fp()  # same kind of crime, same time and place, nothing known about clothes or vehicle
    score, each = points(similarities(a, b), HAND_WEIGHTS)
    assert score == pytest.approx(100 * (0.20 + 0.10) / 0.75)  # category + setting out of what can be read (no actions)
    assert similarities(a, b)[0] is None and similarities(a, b)[3] is None


def test_related_categories_count_half_and_different_ones_nothing():
    assert similarities(fp(), fp(category="burglary"))[2] == 0.5
    assert similarities(fp(), fp(category="murder"))[2] == 0.0


def test_vehicle_type_and_colour():
    car = fp(vehicle_type="car", vehicle_colour="white")
    assert similarities(car, fp(vehicle_type="car", vehicle_colour="white"))[3] == 1.0
    assert similarities(car, fp(vehicle_type="car", vehicle_colour="black"))[3] == 0.5
    assert similarities(car, fp(vehicle_type="car"))[3] == 0.75  # colour unknown on one side
    assert similarities(car, fp(vehicle_type="bus"))[3] == 0.0


def test_trained_weights_are_used_when_sensible_and_the_hand_set_ones_otherwise(tmp_path):
    good = tmp_path / "w.json"
    good.write_text(json.dumps({"weights": [0.5, 0.1, 0.1, 0.2, 0.1], "intercept": -1}))
    assert load_weights(good) == ([0.5, 0.1, 0.1, 0.2, 0.1], "m6 trained")
    for content in ("not json", json.dumps({"weights": [-1, 1, 1, 1, 1]}), json.dumps({"weights": [1, 2]})):
        bad = tmp_path / "bad.json"
        bad.write_text(content)
        assert load_weights(bad) == (HAND_WEIGHTS, "m6 hand-set")
    assert load_weights(tmp_path / "missing.json")[1] == "m6 hand-set"


def test_the_type_of_place_is_read_from_the_scene_name_and_the_name_is_not_kept():
    assert place_type("Raj Jewellers, MG Road") == "shop" and place_type("Central Railway Station") == "station"
    assert place_type("Somewhere unusual") is None


def test_the_fingerprint_uses_confirmed_links_and_strong_suggestions_only(lead, story):
    CorrelationService.refresh(story["case_id"])
    link = Link.objects.get()
    assert link.strength in ("moderate", "strong")
    fingerprint = lambda: SimilarityService.rebuild(story["case_id"]).features  # noqa: E731
    if link.strength == "moderate":
        assert fingerprint()["clothing"] == []  # a suggestion that is not strong, and nobody decided: not used
    LinkReview.objects.create(link=link, user=story["user"], decision="relevant", values={}, model_version="x")
    assert fingerprint()["clothing"] == ["upper_colour=blue"]  # accepted by a person
    LinkReview.objects.create(link=link, user=story["user"], decision="irrelevant", values={}, model_version="x")
    assert fingerprint()["clothing"] == []  # rejected: gone at once


def test_a_fingerprint_holds_no_names_text_title_or_reference(lead, story):
    CorrelationService.refresh(story["case_id"])
    text = json.dumps(SimilarityService.rebuild(story["case_id"]).features).lower()
    for secret in (story["case"].title.lower(), story["case"].reference.lower(), "witness", "hoodie", story["case"].scene_name.lower()):
        assert secret not in text


def accept_the_blue_link(story):
    CorrelationService.refresh(story["case_id"])
    LinkReview.objects.create(link=Link.objects.get(), user=story["user"], decision="relevant", values={}, model_version="x")


def other_case(title, category="theft", members=(), lead_user=None, **features):
    case = Case.objects.create(reference=f"T-{title}", title=title, category=category, scene_name="Secret Street 12",
                               incident_start=timezone.now())
    for user in members:
        CaseMember.objects.create(case=case, user=user, is_lead=user == lead_user)
    CaseFingerprint.objects.create(case=case, version="t", features=fp(category=category, **features))
    return case


def test_a_non_member_sees_score_and_shared_features_and_who_to_contact_but_nothing_identifying(lead, story):
    boss = make_user("boss@example.com", "Lead Investigator")
    for n in range(3):  # the detail must be in at least 3 cases or it is hidden
        other_case(f"Secret theft {n}", members=[boss], lead_user=boss, clothing=["upper_colour=blue"])
    accept_the_blue_link(story)
    body = lead.get(f"/api/cases/{story['case_id']}/similar")
    assert body.status_code == 200
    data = body.json()
    assert len(data["cases"]) == 3 and data["label"] == "Behaviour similarity, not a probability"
    first = data["cases"][0]
    assert first["member"] is False and first["lead"] == [{"name": "boss", "email": "boss@example.com"}]
    assert first["score"] > 20 and "blue top" in first["shared"] and first["parts"]
    raw = body.content.decode()
    for secret in ("Secret theft", "T-Secret", "Secret Street", story["statement"].title, str(story["video"].id),
                   str(story["statement"].id), str(timezone.now().year)):
        assert secret not in raw
    assert not {"title", "reference", "evidence_id", "address", "date"} & set(first)


def test_a_member_of_the_similar_case_sees_its_reference_and_title(lead, story):
    mine = story["user"]
    other_case("Member theft", members=[mine], lead_user=mine)
    data = lead.get(f"/api/cases/{story['case_id']}/similar").json()
    assert data["cases"][0]["member"] is True and data["cases"][0]["title"] == "Member theft"


def test_a_detail_found_in_fewer_than_3_cases_is_not_shown(lead, story):
    boss = make_user("boss@example.com", "Lead Investigator")
    other_case("Rare one", members=[boss], lead_user=boss, clothing=["upper_colour=blue"])
    accept_the_blue_link(story)
    [case] = lead.get(f"/api/cases/{story['case_id']}/similar").json()["cases"]
    assert "blue top" not in case["shared"]  # only two cases have it: it could point to one of them


def test_nothing_similar_gives_an_empty_list_and_a_non_member_of_the_asked_case_gets_not_found(lead, story, other_lead):
    assert lead.get(f"/api/cases/{story['case_id']}/similar").json()["cases"] == []
    assert other_lead.get(f"/api/cases/{story['case_id']}/similar").status_code == 404


def test_a_case_that_is_itself_never_appears_in_its_own_list(lead, story):
    data = lead.get(f"/api/cases/{story['case_id']}/similar").json()
    assert all(c["id"] != str(story["case_id"]) for c in data["cases"])
