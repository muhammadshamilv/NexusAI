import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "ml"))

from nexus_ml.inference.tracks import build_tracks, direction_of  # noqa: E402


def walk(track_id, cls, start, end, x0, x1, y=100, size=80, step=0.1):
    """A box that moves in a straight line, one detection every `step` seconds."""
    rows, n = [], int(round((end - start) / step))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / max(1, n)
        rows.append((start + i * step, (track_id, cls, 0.9, [x, y, x + size, y + size * 2])))
    return rows


def frames_from(*walks):
    by_time = {}
    for rows in walks:
        for t, found in rows:
            by_time.setdefault(round(t, 2), []).append(found)
    return sorted(by_time.items())


def test_one_person_is_one_track_with_start_end_and_direction():
    tracks = build_tracks(frames_from(walk(1, "person", 2.0, 6.0, 50, 400)), 640, 360)
    assert len(tracks) == 1
    t = tracks[0]
    assert (t["start"], t["end"]) == (2.0, 6.0) and t["direction"] == "left to right"
    assert len(t["samples"]) <= 30  # never one row per frame


def test_a_flicker_shorter_than_a_second_is_dropped():
    assert build_tracks(frames_from(walk(1, "person", 2.0, 2.5, 50, 80)), 640, 360) == []


def test_two_passes_are_two_tracks():
    tracks = build_tracks(frames_from(walk(1, "person", 1, 4, 50, 300), walk(2, "person", 10, 13, 300, 50)), 640, 360)
    assert [t["direction"] for t in tracks] == ["left to right", "right to left"]


def test_a_bag_moving_with_a_person_is_attached_to_that_person():
    person = walk(1, "person", 1, 5, 50, 300, size=100)
    bag = walk(2, "backpack", 1, 5, 70, 320, y=120, size=30)  # sits inside the person's box
    other = walk(3, "person", 1, 5, 500, 450, size=100)
    tracks = {t["track_id"]: t for t in build_tracks(frames_from(person, bag, other), 640, 360)}
    assert tracks[2]["holder"] == 1 and tracks[1]["holder"] is None


def test_a_bag_far_from_everyone_has_no_holder():
    tracks = build_tracks(frames_from(walk(1, "person", 1, 5, 50, 100), walk(2, "suitcase", 1, 5, 500, 520)), 640, 360)
    assert {t["track_id"]: t["holder"] for t in tracks}[2] is None


def test_the_class_is_the_most_common_one_in_the_track():
    rows = walk(1, "car", 1, 5, 50, 300)
    rows[3] = (rows[3][0], (1, "truck", 0.5, rows[3][1][3]))
    assert build_tracks(frames_from(rows), 640, 360)[0]["object_class"] == "car"


def test_direction_towards_and_away():
    assert direction_of([300, 100, 330, 160], [250, 50, 400, 350], 640) == "towards the camera"
    assert direction_of([250, 50, 400, 350], [300, 100, 330, 160], 640) == "away from the camera"
    assert direction_of([300, 100, 340, 180], [305, 100, 345, 180], 640) == "staying in one place"
