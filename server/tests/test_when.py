"""Reading the time and place out of a statement. Plain rules, so plain tests."""
from datetime import datetime
from zoneinfo import ZoneInfo

from observations.when import find_places, find_times, read_facts

IST = ZoneInfo("Asia/Kolkata")
INCIDENT = datetime(2026, 12, 28, 16, 30, tzinfo=IST)


def local(value):
    return value.astimezone(IST).strftime("%Y-%m-%d %H:%M")


def test_a_clock_time_with_pm_and_a_spoken_date():
    text = ("I was shutting the shutter on the evening of 28th December 2026 when I heard an argument. "
            "I glanced at my phone to check the time, it was 4:26 PM.")
    (t,) = find_times(text, INCIDENT)
    assert local(t["from"]) == "2026-12-28 16:26" and t["from"] == t["to"]
    assert text[t["start"] : t["end"]] == "4:26 PM"  # the exact words, for highlighting
    assert not t["assumed_date"] and not t["assumed_half_day"] and not t["approximate"]


def test_the_day_number_is_never_read_as_an_hour():
    (t,) = find_times("On 28 December at 9 pm he left", INCIDENT)
    assert local(t["from"]) == "2026-12-28 21:00"


def test_a_time_with_no_date_uses_the_incident_day_and_says_so():
    (t,) = find_times("It was 7:15 pm", INCIDENT)
    assert local(t["from"]) == "2026-12-28 19:15" and t["assumed_date"]


def test_a_missing_year_is_taken_from_the_incident():
    (t,) = find_times("On 3rd January at 6:00 am he arrived", INCIDENT)
    assert local(t["from"]) == "2026-01-03 06:00" and not t["assumed_date"]


def test_am_pm_comes_from_the_day_part_in_the_same_sentence():
    (t,) = find_times("It was nine o'clock in the evening.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 21:00" and not t["assumed_half_day"]
    (t,) = find_times("We left at 10:30 in the morning.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 10:30"


def test_no_am_pm_and_no_day_part_takes_the_closest_to_the_incident_and_says_so():
    (t,) = find_times("It was 4:26 when it happened.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 16:26" and t["assumed_half_day"]


def test_a_24_hour_time_needs_no_guess():
    (t,) = find_times("The alarm went at 16:26.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 16:26" and not t["assumed_half_day"]


def test_about_makes_it_a_fifteen_minute_window_each_way():
    (t,) = find_times("He left at about 5:00 pm.", INCIDENT)
    assert t["approximate"] and local(t["from"]) == "2026-12-28 16:45" and local(t["to"]) == "2026-12-28 17:15"


def test_half_past_and_quarter_to():
    (t,) = find_times("at half past six in the evening", INCIDENT)
    assert local(t["from"]) == "2026-12-28 18:30"
    (t,) = find_times("at quarter to nine at night", INCIDENT)
    assert local(t["from"]) == "2026-12-28 20:45"


def test_only_a_part_of_the_day_gives_a_window():
    (t,) = find_times("It happened in the evening.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 17:00" and local(t["to"]) == "2026-12-28 20:59" and t["approximate"]


def test_no_time_at_all_gives_nothing_and_a_money_amount_is_not_a_time():
    assert find_times("He paid 3.50 rupees and 12 people watched.", INCIDENT) == []
    assert find_times("A date such as 35 March is not a date.", INCIDENT) == []


def test_two_times_are_both_kept():
    times = find_times("He came at 4:00 pm and left at 4:45 pm.", INCIDENT)
    assert [local(t["from"]) for t in times] == ["2026-12-28 16:00", "2026-12-28 16:45"]


def test_places_are_the_words_tagged_place_once_each():
    spans = [
        {"tag": "PLACE", "text": "Station Road", "start": 10, "end": 22, "confidence": 0.9},
        {"tag": "COLOUR", "text": "red", "start": 30, "end": 33, "confidence": 0.9},
        {"tag": "PLACE", "text": "station road", "start": 50, "end": 62, "confidence": 0.9},
        {"tag": "PLACE", "text": "the alley behind the old bakery", "start": 70, "end": 101, "confidence": 0.9},
    ]
    assert [p["text"] for p in find_places(spans)] == ["Station Road", "the alley behind the old bakery"]


def test_read_facts_gives_plain_json():
    facts = read_facts("At 9 pm near Main Road.", [{"tag": "PLACE", "text": "Main Road", "start": 13, "end": 22,
                                                     "confidence": 0.9}], INCIDENT)
    assert facts["times"][0]["from"].startswith("2026-12-28T21:00") and facts["places"][0]["text"] == "Main Road"


def test_minutes_past_and_to_are_read_as_clock_times():
    (t,) = find_times("At about five past ten at night I was at my door.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 21:50" and local(t["to"]) == "2026-12-28 22:20" and t["approximate"]
    (t,) = find_times("It was twenty past three in the afternoon.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 15:20" and not t["approximate"]
    (t,) = find_times("He left at ten to five in the evening.", INCIDENT)
    assert local(t["from"]) == "2026-12-28 16:50"
    (t,) = find_times("at twenty-five past six in the morning", INCIDENT)
    assert local(t["from"]) == "2026-12-28 06:25"
    (t,) = find_times("at ten to one at night", INCIDENT)
    assert local(t["from"]) == "2026-12-28 00:50"  # not 12 hours off, and not the hour before midnight


def test_words_that_only_look_like_a_time_are_not_read_as_one():
    assert find_times("About ten to fifteen people walked past five men.", INCIDENT) == []
    assert find_times("He walked past five people.", INCIDENT) == []
