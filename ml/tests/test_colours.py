"""M2 colour reader: tested on made-up pictures where the right answer is known."""
import cv2
import numpy as np
import pytest

from nexus_ml.inference import colours as c

BGR = {  # (B, G, R)
    "blue": (200, 60, 30), "red": (30, 30, 200), "green": (40, 160, 50), "yellow": (30, 220, 230),
    "black": (15, 15, 15), "white": (240, 240, 240), "grey": (120, 120, 120), "orange": (20, 130, 240),
    "brown": (30, 60, 110), "purple": (160, 40, 120), "pink": (200, 150, 250),
}


@pytest.mark.parametrize("name", list(BGR))
def test_each_plain_colour_is_named_correctly(name):
    frame = np.full((120, 120, 3), BGR[name], np.uint8)
    counts = c.region_counts(frame, [0, 0, 120, 120], "vehicle")
    assert c.decide(counts)["value"] == name


def test_blue_top_and_black_trousers():
    frame = np.full((400, 200, 3), 110, np.uint8)
    frame[100:200, 50:150] = BGR["blue"]
    frame[200:330, 50:150] = BGR["black"]
    box = [40, 80, 160, 340]
    assert c.decide(c.region_counts(frame, box, "upper"))["value"] == "blue"
    assert c.decide(c.region_counts(frame, box, "lower"))["value"] == "black"


def test_half_and_half_is_mixed_not_a_guess():
    frame = np.full((120, 120, 3), BGR["red"], np.uint8)
    frame[:, 46:74] = BGR["green"]
    frame[:, 74:] = BGR["blue"]   # three even stripes
    assert c.decide(c.region_counts(frame, [0, 0, 120, 120], "vehicle"))["value"] == "mixed"


def test_too_small_is_unknown():
    frame = np.full((40, 40, 3), BGR["red"], np.uint8)
    assert c.decide(c.region_counts(frame, [0, 0, 8, 8], "vehicle")) == {"value": "unknown", "confidence": 0.0}


def test_black_and_white_frame_has_no_colour():
    grey = np.full((180, 320, 3), 100, np.uint8)
    assert c.coloured_share(grey) < c.MONOCHROME_SHARE
    colour = np.full((180, 320, 3), BGR["green"], np.uint8)
    assert c.coloured_share(colour) > 0.5


def test_pick_samples_keeps_big_ones_spread_over_time():
    samples = [[i * 0.1, 0, 0, 10 + i, 10 + i] for i in range(30)]
    picked = c.pick_samples(samples)
    assert len(picked) == c.BEST_CROPS
    times = [p[0] for p in picked]
    assert times == sorted(times) and times[0] < 1 and times[-1] > 2


def write_video(path, colour_of_person, fps=10, seconds=3, grey=False):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 240))
    for _ in range(fps * seconds):
        frame = np.full((240, 320, 3), 110, np.uint8)
        if not grey:
            frame[60:130, 120:180] = BGR[colour_of_person[0]]
            frame[130:200, 120:180] = BGR[colour_of_person[1]]
        writer.write(frame)
    writer.release()


def fake_track(object_class="person"):
    samples = [[round(i * 0.3, 2), 100, 50, 200, 210] for i in range(10)]
    return {"track_id": 1, "object_class": object_class, "samples": samples}


def test_a_video_track_gets_its_colours(tmp_path):
    write_video(tmp_path / "a.mp4", ("blue", "black"))
    tracks = [fake_track()]
    report = c.add_colours(str(tmp_path / "a.mp4"), tracks, 10.0)
    assert report["monochrome"] is False and report["frames_used"] > 0
    assert tracks[0]["colours"]["upper_colour"]["value"] == "blue"
    assert tracks[0]["colours"]["lower_colour"]["value"] == "black"


def test_a_black_and_white_video_says_unknown(tmp_path):
    write_video(tmp_path / "n.mp4", ("blue", "black"), grey=True)
    tracks = [fake_track()]
    report = c.add_colours(str(tmp_path / "n.mp4"), tracks, 10.0)
    assert report["monochrome"] is True
    assert tracks[0]["colours"]["upper_colour"]["value"] == "unknown"


def test_a_car_and_a_bag_get_one_colour_each(tmp_path):
    write_video(tmp_path / "a.mp4", ("red", "red"))
    tracks = [fake_track("car"), fake_track("handbag")]
    c.add_colours(str(tmp_path / "a.mp4"), tracks, 10.0)
    assert tracks[0]["colours"] == {"colour": {"value": "red", "confidence": tracks[0]["colours"]["colour"]["confidence"]}}
    assert tracks[1]["colours"]["colour"]["value"] == "red"


def test_a_picture_gets_colours(tmp_path):
    frame = np.full((400, 200, 3), 110, np.uint8)
    frame[100:200, 50:150] = BGR["blue"]
    frame[200:330, 50:150] = BGR["black"]
    cv2.imwrite(str(tmp_path / "p.jpg"), frame)
    [answer] = c.read_picture_colours(str(tmp_path / "p.jpg"), [("person", [40, 80, 160, 340])])
    assert answer["upper_colour"]["value"] == "blue" and answer["lower_colour"]["value"] == "black"


def test_light_grey_in_dim_video_is_called_white_but_dark_grey_stays_grey():
    frame = np.full((120, 120, 3), 135, np.uint8)
    counts, light = c.region_stats(frame, [0, 0, 120, 120], "vehicle")
    assert c.decide(counts, light)["value"] == "white"
    frame = np.full((120, 120, 3), 100, np.uint8)
    counts, light = c.region_stats(frame, [0, 0, 120, 120], "vehicle")
    assert c.decide(counts, light)["value"] == "grey"


def test_white_balance_removes_a_blue_cast_but_leaves_a_plain_scene_alone():
    tinted = np.full((100, 100, 3), (200, 150, 110), np.uint8)   # a grey scene seen through a blue tint
    fixed = c.white_balance(tinted)
    assert int(fixed[..., 0].mean()) - int(fixed[..., 2].mean()) < 6
    plain = np.full((100, 100, 3), 120, np.uint8)
    assert (c.white_balance(plain) == plain).all()
    assert c.white_balance(tinted, "median").shape == tinted.shape
