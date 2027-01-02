"""Search the evidence in a case with a plain sentence."""
import pytest

from cases.models import Case, CaseMember
from conftest import CASE_BODY
from observations.utils import load_taxonomy
from search.parser import parse_query
from test_correlation import at, make_evidence, make_obs


def parse(text):
    return parse_query(text, load_taxonomy())


def test_a_person_in_a_blue_hoodie_with_a_black_backpack():
    p = parse("person in a blue hoodie with a black backpack")
    assert p["classes"] == ["person"]
    assert p["attributes"] == {"upper_colour": "blue", "carried_colour": "black"}
    assert any("hoodie" in note for note in p["unread"])  # clothing types are not read, and it says so


def test_a_bag_and_a_top_together_mean_a_person_wearing_and_carrying():
    p = parse("black backpack and blue top")
    assert p["classes"] == ["person"] and p["attributes"] == {"carried_colour": "black", "upper_colour": "blue"}
    assert parse("blue top and black trousers with a red bag")["attributes"] == {
        "upper_colour": "blue", "lower_colour": "black", "carried_colour": "red"}


def test_a_bare_garment_means_a_person():
    assert parse("red jacket and black jeans")["attributes"] == {"upper_colour": "red", "lower_colour": "black"}


def test_a_standalone_bag_or_vehicle_colour():
    assert parse("black backpack") == {**parse("black backpack"), "classes": ["backpack"], "attributes": {"colour": "black"}}
    assert parse("white motorbike")["classes"] == ["motorcycle"]
    assert parse("grey rucksack")["classes"] == ["backpack"]
    assert parse("a black bag")["classes"] == ["backpack", "handbag", "suitcase"]


def test_words_it_cannot_understand_are_named_not_guessed():
    assert "error" in parse("someone suspicious")
    assert "error" in parse("person entering shop")  # no colour to search by
    assert "error" in parse("blue trousers on a car")  # trousers belong to people
    assert any("actions" in n for n in parse("blue car leaving")["unread"])


@pytest.fixture
def scene(lead):
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    case = Case.objects.get(id=case_id)
    user = CaseMember.objects.get(case=case).user
    video = make_evidence(case, user, "video", "Gate camera")
    blue = make_obs(video, "video", "person", {"upper_colour": "blue", "lower_colour": "black"}, start=at(22), end=at(22, 1))
    red = make_obs(video, "video", "person", {"upper_colour": "red"}, start=at(21), end=at(21, 1))
    car = make_obs(video, "video", "car", {"colour": "white"}, start=at(20), end=at(20, 1))
    return {"case_id": case_id, "blue": blue, "red": red, "car": car}


def search(client, scene, text, **extra):
    return client.post(f"/api/cases/{scene['case_id']}/search", {"query": text, **extra}, format="json")


def test_a_search_returns_only_real_matches_with_reasons(lead, scene):
    body = search(lead, scene, "person in a blue hoodie").json()
    assert [r["observation_id"] for r in body["results"]] == [str(scene["blue"].id)]
    assert body["understood"] == "Person · top blue"
    result = body["results"][0]
    assert result["strength"] in ("moderate", "strong") and result["evidence"]["kind"] == "video"
    texts = " ".join(r["text"] for r in result["reasons"])
    assert "your search says blue" in texts and "the statement" not in texts


def test_a_vehicle_search_and_no_good_match(lead, scene):
    assert [r["observation_id"] for r in search(lead, scene, "white car").json()["results"]] == [str(scene["car"].id)]
    none = search(lead, scene, "green car").json()
    assert none["results"] == [] and none["message"].startswith("No good match")


def test_a_mismatch_is_not_a_result(lead, scene):
    assert search(lead, scene, "person in a green jacket").json()["results"] == []


def test_a_search_without_anything_to_look_for_explains(lead, scene):
    body = search(lead, scene, "suspicious man").json()
    assert body["results"] == [] and "colour" in body["message"]


def test_the_search_is_kept_but_the_log_never_holds_the_words(lead, scene):
    from activity.models import ActivityLog
    from search.models import Search

    search(lead, scene, "person in a blue hoodie")
    assert Search.objects.count() == 1 and Search.objects.get().result_count == 1
    text = " ".join(e.sentence + e.action for e in ActivityLog.objects.all())
    assert "evidence.searched" in text and "hoodie" not in text


def test_a_stranger_cannot_search(lead, scene, client):
    assert client.post(f"/api/cases/{scene['case_id']}/search", {"query": "white car"}, format="json").status_code in (401, 403)


# ---- search by how a person looks (the picture model, faked here) ----

@pytest.fixture
def looks(monkeypatch):
    """The sentence gets the numbers [1, 0]. A person whose numbers are [1, 0] looks just like it."""
    from search import embedding

    monkeypatch.setattr(embedding, "text_vector", lambda text: [1.0, 0.0])


def give(obs, vector):
    from search.models import PersonVector

    PersonVector.objects.create(observation=obs, vector=vector, model_version="fake")


def test_a_good_look_is_added_as_a_reason_and_says_it_is_a_guess(lead, scene, looks):
    give(scene["blue"], [1.0, 0.0])
    give(scene["red"], [0.0, 1.0])
    body = search(lead, scene, "person in a blue hoodie").json()
    assert [r["observation_id"] for r in body["results"]] == [str(scene["blue"].id)]
    assert any(r["code"] == "looks_like" and "guess" in r["text"] for r in body["results"][0]["reasons"])
    assert "compared with how each person looks" in body["notice"]
    assert not any("hoodie" in n for n in body["unread"])  # the look took the clothing word into account


def test_the_look_never_brings_back_a_colour_clash(lead, scene, looks):
    give(scene["blue"], [0.0, 1.0])
    give(scene["red"], [1.0, 0.0])  # the red person looks most like the words, but the top is red, not blue
    ids = [r["observation_id"] for r in search(lead, scene, "person in a blue hoodie").json()["results"]]
    assert str(scene["red"].id) not in ids and str(scene["blue"].id) in ids


def test_a_person_with_unreadable_colours_can_still_show_up_as_a_weak_guess(lead, scene, looks):
    video = scene["blue"].evidence
    unknown = make_obs(video, "video", "person", {}, start=at(23), end=at(23, 1))
    give(unknown, [1.0, 0.0])
    give(scene["blue"], [0.6, 0.8])
    body = search(lead, scene, "person in a blue hoodie").json()
    weak = [r for r in body["results"] if r["observation_id"] == str(unknown.id)]
    assert len(weak) == 1 and weak[0]["strength"] == "weak"
    assert "only a guess" in weak[0]["reasons"][0]["text"]
    assert body["results"][-1]["observation_id"] == str(unknown.id)  # below the colour matches


def test_when_the_model_is_silent_search_still_works_and_says_so(lead, scene):
    give(scene["blue"], [1.0, 0.0])  # the test setup's model never answers
    body = search(lead, scene, "person in a blue hoodie").json()
    assert [r["observation_id"] for r in body["results"]] == [str(scene["blue"].id)]
    assert "did not answer in time" in body["notice"]


def test_without_any_numbers_there_is_no_model_notice(lead, scene, looks):
    assert search(lead, scene, "person in a blue hoodie").json()["notice"] is None
    assert search(lead, scene, "white car").json()["notice"] is None  # a car is never looked up by its look


def test_people_are_given_numbers_when_evidence_is_read_and_again_replaced(scene, monkeypatch):
    from search import embedding
    from search.models import PersonVector

    evidence = scene["blue"].evidence
    evidence.kind, evidence.file_path = "image", "x/y.jpg"
    evidence.save()
    scene["blue"].box = {"x1": 0, "y1": 0, "x2": 50, "y2": 100, "width": 200, "height": 200}
    scene["blue"].save()
    monkeypatch.setattr(embedding, "safe_absolute_path", lambda p: p)
    monkeypatch.setattr(embedding, "cut_out", lambda *a: (object(), 100))
    assert embedding.index_people(evidence.id) == 1
    assert embedding.index_people(evidence.id) == 1  # twice gives one, not two
    assert PersonVector.objects.count() == 1 and PersonVector.objects.get().vector == [1.0, 0.0]


# ---- feedback on a search result ----

def feedback(client, scene, body, search_id):
    return client.post(f"/api/cases/{scene['case_id']}/search/{search_id}/feedback", body, format="json")


def test_feedback_is_kept_with_the_comparison_values_and_never_edited(lead, scene):
    from search.models import SearchFeedback

    answer = search(lead, scene, "person in a blue hoodie").json()
    obs = answer["results"][0]["observation_id"]
    first = feedback(lead, scene, {"observation_id": obs, "decision": "irrelevant", "note": "wrong jacket"}, answer["search_id"])
    assert first.status_code == 201
    second = feedback(lead, scene, {"observation_id": obs, "decision": "relevant"}, answer["search_id"])
    assert second.status_code == 201
    rows = list(SearchFeedback.objects.order_by("created_at"))
    assert [r.decision for r in rows] == ["irrelevant", "relevant"]  # both stay: the newest is the current one
    assert rows[0].note == "wrong jacket" and rows[0].model_version == answer["model_version"]
    assert rows[0].values["strength"] in ("strong", "moderate") and "upper_colour" in rows[0].values["understood"]["attributes"]
    assert rows[0].values["reason_codes"]  # what the result was made from


def test_feedback_only_for_a_result_that_was_shown_and_only_by_a_reviewer(lead, scene, viewer):
    answer = search(lead, scene, "person in a blue hoodie").json()
    shown = answer["results"][0]["observation_id"]
    not_shown = str(scene["red"].id)
    assert feedback(lead, scene, {"observation_id": not_shown, "decision": "relevant"}, answer["search_id"]).status_code == 404
    assert feedback(lead, scene, {"observation_id": shown, "decision": "maybe"}, answer["search_id"]).status_code == 400
    assert feedback(viewer, scene, {"observation_id": shown, "decision": "relevant"}, answer["search_id"]).status_code in (403, 404)


def test_feedback_is_logged_without_saying_about_what(lead, scene):
    from activity.models import ActivityLog

    answer = search(lead, scene, "person in a blue hoodie").json()
    feedback(lead, scene, {"observation_id": answer["results"][0]["observation_id"], "decision": "relevant", "note": "secret note"}, answer["search_id"])
    text = " ".join(e.sentence + e.action for e in ActivityLog.objects.all())
    assert "search.feedback" in text and "secret note" not in text and "hoodie" not in text


def test_search_help_gives_buttons_a_summary_and_what_nothing_shows(lead, scene):
    case = Case.objects.get(id=scene["case_id"])
    user = CaseMember.objects.get(case=case).user
    statement = make_evidence(case, user, "statement", "Homeowner", text="x")
    statement.witness_label = "Witness 2"
    statement.save()
    make_obs(statement, "text", "car", {"colour": "white"}, text_start=0, text_end=5)  # the video shows a white car
    make_obs(statement, "text", "car", {"colour": "green"}, text_start=6, text_end=11)  # nothing shows a green one
    make_obs(statement, "text", "person", {"upper_colour": "blue", "lower_colour": "black"}, text_start=12, text_end=20)
    make_obs(statement, "text", "person", {"upper_colour": "pink"}, text_start=21, text_end=25, is_negated=True)
    body = lead.get(f"/api/cases/{scene['case_id']}/search-help").json()

    queries = [b["query"] for b in body["buttons"]]
    assert queries == ["white car", "green car", "person in a blue top and black trousers"]  # the negated pink top is left out
    assert body["not_seen"] == [{"query": "green car", "said_by": "Witness 2"}]  # the blue top IS in the video, the white car too
    groups = {g["group"]: g for g in body["summary"]}
    assert groups["Cars"]["items"] == [{"label": "white", "count": 1, "query": "white car"}]
    assert {i["label"] for i in groups["People"]["items"]} == {"blue top", "red top"}


def test_a_thing_with_an_unreadable_colour_is_never_called_not_seen(lead, scene):
    case = Case.objects.get(id=scene["case_id"])
    user = CaseMember.objects.get(case=case).user
    video = make_evidence(case, user, "video", "Night camera")
    make_obs(video, "video", "car", {"colour": "unknown"}, start=at(23), end=at(23, 1))
    statement = make_evidence(case, user, "statement", "Witness")
    make_obs(statement, "text", "car", {"colour": "green"}, text_start=0, text_end=5)
    body = lead.get(f"/api/cases/{scene['case_id']}/search-help").json()
    assert body["not_seen"] == []  # the dark car could be the green one
    assert {g["group"]: g for g in body["summary"]}["Cars"]["unreadable"] == 1


def test_search_help_is_for_case_members_only(other_lead, scene):
    assert other_lead.get(f"/api/cases/{scene['case_id']}/search-help").status_code == 404


def test_an_accepted_search_result_is_kept_until_it_is_rejected(lead, scene):
    answer = search(lead, scene, "person in a blue hoodie").json()
    obs = answer["results"][0]["observation_id"]
    url = f"/api/cases/{scene['case_id']}/search-kept"
    assert lead.get(url).json() == []
    feedback(lead, scene, {"observation_id": obs, "decision": "relevant"}, answer["search_id"])
    kept = lead.get(url).json()
    assert len(kept) == 1 and kept[0]["observation_id"] == obs and kept[0]["query"] == "person in a blue hoodie"
    assert any("your search says blue, and the video shows blue" in r["text"] for r in kept[0]["reasons"])
    feedback(lead, scene, {"observation_id": obs, "decision": "irrelevant"}, answer["search_id"])  # the newest decision wins
    assert lead.get(url).json() == []
    feedback(lead, scene, {"observation_id": obs, "decision": "needs_review"}, answer["search_id"])
    assert lead.get(url).json() == []  # needs review is not the same as accepted


def test_kept_results_are_for_case_members_only(other_lead, scene):
    assert other_lead.get(f"/api/cases/{scene['case_id']}/search-kept").status_code == 404


# ---- a person and a car in one sentence ---------------------------------------------------------

def test_a_sentence_can_name_a_person_and_a_car():
    p = parse("person in a black jacket with a black bag getting into a white car")
    assert p["classes"] == ["person"] and p["attributes"] == {"upper_colour": "black", "carried_colour": "black"}
    assert p["companion"] == {"classes": ["car"], "attributes": {"colour": "white"}}
    assert p["understood"] == "Person · top black · bag black + Car · colour white"
    assert parse("black bag and white car")["companion"]["classes"] == ["car"]
    assert parse("person in a blue hoodie")["companion"] is None and parse("white car")["companion"] is None
    assert "error" in parse("blue trousers on a car")  # a car with no colour of its own is still a mistake


def test_things_found_together_at_the_same_moment_come_first(lead, scene):
    video = scene["blue"].evidence
    near = make_obs(video, "video", "car", {"colour": "white"}, start=at(22, 0), end=at(22, 1))  # beside the blue person
    body = search(lead, scene, "person in a blue hoodie and a white car").json()
    assert body["understood"] == "Person · top blue + Car · colour white"
    [pair] = body["combined"]
    assert {p["observation_id"] for p in pair["parts"]} == {str(scene["blue"].id), str(near.id)}
    assert pair["strength"] in ("moderate", "strong") and pair["evidence"]["kind"] == "video"
    # the white car seen two hours earlier is a single result below, and nothing is shown twice
    assert [r["observation_id"] for r in body["results"]] == [str(scene["car"].id)]


def test_no_pair_when_the_two_things_are_far_apart_in_time(lead, scene):
    body = search(lead, scene, "person in a blue hoodie and a white car").json()  # blue at 22:00, car at 20:00
    assert body["combined"] == []
    assert {r["observation_id"] for r in body["results"]} == {str(scene["blue"].id), str(scene["car"].id)}


def test_a_pair_can_be_accepted_through_feedback_on_both_and_both_are_kept(lead, scene):
    near = make_obs(scene["blue"].evidence, "video", "car", {"colour": "white"}, start=at(22, 0), end=at(22, 1))
    body = search(lead, scene, "person in a blue hoodie and a white car").json()
    for part in body["combined"][0]["parts"]:
        assert feedback(lead, scene, {"observation_id": part["observation_id"], "decision": "relevant"}, body["search_id"]).status_code == 201
    kept = lead.get(f"/api/cases/{scene['case_id']}/search-kept").json()
    assert {k["observation_id"] for k in kept} == {str(scene["blue"].id), str(near.id)}
    car = next(k for k in kept if k["observation_id"] == str(near.id))
    assert any("your search says white" in r["text"] for r in car["reasons"])  # the car is judged by the car's words
