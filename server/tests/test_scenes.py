"""Scenes: details from one statement that match the same moment of one video. The rules are tested one by one."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from correlation.models import Link
from correlation.scenes import build_scenes
from correlation.service import CorrelationService
from test_correlation import at, make_obs, story  # noqa: F401  (story is a fixture)

IST = timezone(timedelta(hours=5, minutes=30))
BASE = datetime(2026, 1, 2, 22, 0, tzinfo=IST)
_next = iter(range(1, 10_000))


def ids(n):
    return [f"id{next(_next)}" for _ in range(n)]


def link(detail, thing, start=0, end=None, strength="moderate", score=1.0, ea="s1", eb="v1"):
    """A link from statement detail `detail` to thing `thing` seen from `start` to `end` seconds after 22:00."""
    begin = BASE + timedelta(seconds=start) if start is not None else None
    finish = BASE + timedelta(seconds=end if end is not None else start) if start is not None else None
    return SimpleNamespace(
        id=f"L{next(_next)}", observation_a_id=detail, observation_b_id=thing, evidence_a_id=ea, evidence_b_id=eb,
        strength=strength, score=score,
        labels={"b": {"starts_at": begin.isoformat() if begin else None, "ends_at": finish.isoformat() if finish else None}},
    )


def test_a_person_and_a_car_seen_together_make_one_scene():
    scenes = build_scenes([link("hoodie", "p1", 10), link("car", "c1", 15)])
    assert len(scenes) == 1
    assert scenes[0]["detail_count"] == 2 and scenes[0]["thing_count"] == 2 and len(scenes[0]["link_ids"]) == 2


def test_one_detail_alone_is_not_a_scene():
    assert build_scenes([link("hoodie", "p1", 10), link("hoodie", "p2", 12)]) == []


def test_two_details_on_the_same_person_make_a_scene_of_one_thing():
    [scene] = build_scenes([link("shirt", "p1", 10), link("shorts", "p1", 10)])
    assert scene["detail_count"] == 2 and scene["thing_count"] == 1


def test_things_far_apart_in_time_are_not_joined():
    assert build_scenes([link("hoodie", "p1", 10), link("car", "c1", 120)]) == []


def test_a_car_visible_for_minutes_joins_the_moment_a_person_walks_up_to_it():
    links = [link("car", "c1", 0, 300), link("hoodie", "p1", 200, 210)]
    [scene] = build_scenes(links)
    assert scene["detail_count"] == 2
    assert scene["starts_at"].startswith("2026-01-02T22:03:20")  # the time shown is the person's moment


def test_each_person_gets_their_own_scene_with_the_same_parked_car():
    links = [link("car", "c1", 0, 600), link("hoodie", "p1", 100, 105), link("hoodie", "p2", 400, 405)]
    scenes = build_scenes(links)
    assert len(scenes) == 2 and all(s["detail_count"] == 2 for s in scenes)


def test_a_different_video_or_statement_is_never_mixed_in():
    assert build_scenes([link("hoodie", "p1", 10, eb="v1"), link("car", "c1", 12, eb="v2")]) == []
    assert build_scenes([link("hoodie", "p1", 10, ea="s1"), link("car", "c1", 12, ea="s2")]) == []


def test_a_scene_says_how_many_details_sit_on_one_thing():
    [scene] = build_scenes([link("jacket", "p1", 10), link("coat", "p1", 10), link("van", "v1", 12)])
    assert scene["detail_count"] == 3 and scene["together"] == 2  # the van is a different thing
    [scene] = build_scenes([link("hoodie", "p1", 10), link("car", "c1", 12)])
    assert scene["together"] == 1  # person and car: close in time, never the same box


def test_details_on_the_same_thing_rank_above_more_details_on_different_things():
    links = [
        link("a", "p1", 10), link("b", "p1", 10),                                     # 2 details, one person
        link("x", "q1", 500), link("y", "c1", 502), link("z", "c2", 504),             # 3 details, three things
    ]
    assert [s["together"] for s in build_scenes(links)] == [2, 1]


def test_the_scene_with_more_details_comes_first_then_the_higher_score():
    links = [
        link("hoodie", "p1", 10, score=5), link("car", "c1", 12, score=5),                                  # 2 details
        link("a", "p2", 500, score=1), link("b", "c2", 502, score=1), link("c", "c3", 505, score=1),         # 3 details
    ]
    counts = [s["detail_count"] for s in build_scenes(links)]
    assert counts == [3, 2]


def test_a_scene_score_counts_each_detail_once_by_its_best_link():
    links = [link("hoodie", "p1", 10, score=2.0), link("hoodie", "p2", 11, score=3.0), link("car", "c1", 12, score=1.0)]
    [scene] = build_scenes(links)
    assert scene["score"] == 4.0  # 3.0 (best hoodie) + 1.0 (car)


def test_the_same_person_cards_sit_next_to_each_other():
    links = [link("shirt", "p1", 10), link("car", "c1", 12), link("shorts", "p1", 10)]
    [scene] = build_scenes(links)
    by_id = {l.id: l.observation_b_id for l in links}
    things = [by_id[i] for i in scene["link_ids"]]
    assert things in (["p1", "p1", "c1"], ["c1", "p1", "p1"])


def test_links_without_a_side_or_without_a_time_do_not_break_it():
    lost = link("hoodie", None, 10)
    assert build_scenes([lost, link("car", "c1", 12)]) == []
    [scene] = build_scenes([link("hoodie", "p1", None), link("car", "c1", None)])
    assert scene["starts_at"] is None and scene["detail_count"] == 2


def test_a_scene_holds_one_match_for_each_detail_not_every_candidate():
    links = [
        link("hoodie", "p1", 10, strength="strong", score=3), link("hoodie", "p2", 11, strength="moderate", score=2),
        link("car", "c1", 12, score=1),
    ]
    [scene] = build_scenes(links)
    chosen = {l.id: l for l in links}
    assert [chosen[i].observation_b_id for i in scene["link_ids"]] == ["p1", "c1"]  # the weaker person is not in the scene
    assert scene["detail_count"] == 2 and len(scene["link_ids"]) == 2


def test_a_match_a_person_already_accepted_stays_in_the_scene():
    links = [
        link("hoodie", "p1", 10, strength="strong", score=3), link("hoodie", "p2", 11, strength="weak", score=1),
        link("car", "c1", 12, score=1),
    ]
    [scene] = build_scenes(links, accepted={links[1].id})
    assert links[1].id in scene["link_ids"] and links[0].id not in scene["link_ids"]


def test_the_same_choices_in_two_overlapping_moments_make_one_scene():
    links = [link("car", "c1", 0, 300), link("hoodie", "p1", 100, 105), link("coat", "p1", 100, 105)]
    assert len(build_scenes(links)) == 1  # the car alone at the start is no scene, and the person's moment counts once


def test_a_scene_inside_a_bigger_scene_is_dropped():
    links = [
        link("a", "p1", 10), link("b", "p1", 10), link("c", "c1", 12),   # one moment: a, b, c
        link("a", "p1", 10), link("b", "p1", 10),                         # same person alone would be a smaller scene
    ]
    scenes = build_scenes(links)
    assert [s["detail_count"] for s in scenes] == [3]


# ---- through the site ----------------------------------------------------------------------------

def add_car(story, start=at(22), end=at(22, 1)):
    make_obs(story["statement"], "text", "car", {"colour": "white"}, text_start=0, text_end=5)
    make_obs(story["video"], "video", "car", {"colour": "white"}, start=start, end=end)


def test_the_site_joins_a_person_and_a_car_into_a_scene(lead, story):
    add_car(story)
    CorrelationService.refresh(story["case_id"])
    scenes = lead.get(f"/api/cases/{story['case_id']}/links/scenes").json()
    assert len(scenes) == 1 and scenes[0]["detail_count"] == 2
    listed = {l["id"] for l in lead.get(f"/api/cases/{story['case_id']}/links").json()}
    assert set(scenes[0]["link_ids"]) <= listed  # every scene card is a real link


def test_a_rejected_link_leaves_the_scene(lead, story):
    add_car(story)
    CorrelationService.refresh(story["case_id"])
    car_link = Link.objects.get(observation_a__object_class="car")
    lead.post(f"/api/cases/{story['case_id']}/links/{car_link.id}/review", {"decision": "irrelevant"}, format="json")
    assert lead.get(f"/api/cases/{story['case_id']}/links/scenes").json() == []


def test_cars_far_apart_in_time_make_no_scene_on_the_site(lead, story):
    add_car(story, start=at(23, 30), end=at(23, 31))
    CorrelationService.refresh(story["case_id"])
    assert lead.get(f"/api/cases/{story['case_id']}/links/scenes").json() == []


def test_scenes_are_for_members_only(other_lead, lead, story):
    assert other_lead.get(f"/api/cases/{story['case_id']}/links/scenes").status_code == 404
