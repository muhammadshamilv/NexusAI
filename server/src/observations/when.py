"""Finds the time and the places a statement talks about. Plain rules, no model.

    facts = read_facts(text, spans, incident_start)

Times are read with rules, because "4:26 PM" must always mean 16:26. Places come from the words M4 tagged
PLACE. Nothing here is guessed silently: when the date or AM/PM is missing and we fill it in, the result
says so (`assumed_date`, `assumed_half_day`) and the page shows it.
"""
import re
from datetime import date, datetime, time, timedelta

from django.utils import timezone

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
    "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
NUMBER = "|".join(NUMBER_WORDS) + r"|\d{1,2}"
MINUTE_WORDS = {"five": 5, "ten": 10, "twenty": 20, "twenty five": 25, "twenty-five": 25}
MINUTES = "|".join(sorted(MINUTE_WORDS, key=len, reverse=True)) + r"|\d{1,2}"

DATES = [  # day first, as in India
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH})\b\.?,?(?:\s+(\d{{4}}))?", re.I), "dmy"),
    (re.compile(rf"\b({MONTH})\b\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b,?(?:\s+(\d{{4}}))?", re.I), "mdy"),
    (re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b"), "num"),
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "iso"),
]
CLOCKS = [
    (re.compile(r"\b(\d{1,2})[:.](\d{2})\s*([ap])\.?m\b", re.I), "hm_meridiem"),
    (re.compile(r"\b(\d{1,2}):(\d{2})\b"), "hm"),
    (re.compile(r"\b(\d{1,2})\s*([ap])\.?m\b", re.I), "h_meridiem"),
    (re.compile(rf"\b({NUMBER})\s*o'?\s?clock\b", re.I), "oclock"),
    (re.compile(rf"\b(half past|quarter past|quarter to)\s+({NUMBER})\b", re.I), "fraction"),
    (re.compile(rf"\b({MINUTES})\s+past\s+({NUMBER})\b", re.I), "minutes_past"),  # "five past ten"
    # "ten to five" is only a time after a word like "at", so "ten to fifteen people" is not read as one
    (re.compile(rf"\b(?:at|about|around|by|until|till|before|after|was|near|nearly|almost)\s+({MINUTES})\s+to\s+({NUMBER})\b", re.I), "minutes_to"),
]
DAY_PARTS = {"morning": (6, 12), "afternoon": (12, 17), "evening": (17, 21), "night": (21, 24)}
DAY_PART = re.compile(r"\b(morning|afternoon|evening|night)\b", re.I)
ABOUT = re.compile(r"\b(about|around|roughly|approximately|nearly|almost|somewhere)\b[\s\w]{0,12}$", re.I)
SENTENCE_BREAK = re.compile(r"[.!?\n]")
MAX_PLACES = 10


def _number(word: str) -> int:
    return NUMBER_WORDS.get(word.lower()) or int(word)


def _dates(text: str, year: int) -> list[tuple[date, int, int]]:
    found = []
    for pattern, kind in DATES:
        for m in pattern.finditer(text):
            try:
                if kind == "dmy":
                    day, month, y = int(m[1]), MONTHS[m[2].lower()], int(m[3]) if m[3] else year
                elif kind == "mdy":
                    month, day, y = MONTHS[m[1].lower()], int(m[2]), int(m[3]) if m[3] else year
                elif kind == "num":
                    day, month, y = int(m[1]), int(m[2]), int(m[3])
                else:
                    y, month, day = int(m[1]), int(m[2]), int(m[3])
                found.append((date(y, month, day), m.start(), m.end()))
            except (ValueError, KeyError):
                continue  # "35 March" is not a date
    return sorted(found, key=lambda d: d[1])


def _mask(text: str, spans: list[tuple[int, int]]) -> str:
    """Blank out the dates, so the "28" in "28 December" is never read as a clock time."""
    chars = list(text)
    for start, end in spans:
        chars[start:end] = " " * (end - start)
    return "".join(chars)


def _sentence(text: str, position: int) -> str:
    start = max((m.end() for m in SENTENCE_BREAK.finditer(text, 0, position)), default=0)
    end = SENTENCE_BREAK.search(text, position)
    return text[start : end.start() if end else len(text)]


def _clocks(masked: str) -> list[dict]:
    """[{start, end, hour, minute, meridiem ('am'/'pm'/None)}], each place in the text once."""
    found, taken = [], []
    for pattern, kind in CLOCKS:
        for m in pattern.finditer(masked):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            hour, minute, meridiem = None, 0, None
            if kind == "hm_meridiem":
                hour, minute, meridiem = int(m[1]), int(m[2]), m[3].lower() + "m"
            elif kind == "hm":
                hour, minute = int(m[1]), int(m[2])
            elif kind == "h_meridiem":
                hour, meridiem = int(m[1]), m[2].lower() + "m"
            elif kind == "oclock":
                hour = _number(m[1])
            elif kind in ("minutes_past", "minutes_to"):
                minutes = MINUTE_WORDS.get(m[1].lower().replace("  ", " ")) or int(m[1])
                base = _number(m[2])
                if not 0 < minutes < 60:
                    continue
                hour, minute = (base, minutes) if kind == "minutes_past" else ((base - 1) or 12, 60 - minutes)
            else:
                base = _number(m[2])
                phrase = m[1].lower()
                hour, minute = (base, 30) if phrase == "half past" else (base, 15) if phrase == "quarter past" else ((base - 1) or 12, 45)
            if not (0 <= minute < 60) or hour > 24 or (meridiem and not 1 <= hour <= 12):
                continue
            taken.append((m.start(), m.end()))
            found.append({"start": m.start(1) if kind == "minutes_to" else m.start(), "end": m.end(), "hour": hour, "minute": minute, "meridiem": meridiem})
    return sorted(found, key=lambda c: c["start"])


def _resolve_hour(clock: dict, text: str, incident: datetime) -> tuple[int, bool]:
    """24-hour hour, and whether AM/PM had to be assumed."""
    hour, meridiem = clock["hour"], clock["meridiem"]
    if meridiem:
        return (hour % 12) + (12 if meridiem == "pm" else 0), False
    if hour >= 13 or hour == 0:
        return hour % 24, False  # 16:26 or 00:10 cannot mean anything else
    part = DAY_PART.search(_sentence(text, clock["start"]))
    if part:
        word = part.group(1).lower()
        if word == "morning":
            return hour % 12, False
        if word in ("afternoon", "evening"):
            return (hour % 12) + 12, False
        if hour == 12:
            return 0, False  # twelve at night is midnight
        return ((hour % 12) + 12 if hour >= 6 else hour % 12), False  # night: 10 -> 22, 2 -> 2
    # No help in the words: take the reading closest to the time of the incident, and say so.
    local = timezone.localtime(incident)
    options = [hour % 12, (hour % 12) + 12]
    return min(options, key=lambda h: abs(h * 60 - (local.hour * 60 + local.minute))), True


def find_times(text: str, incident_start: datetime) -> list[dict]:
    zone = timezone.get_current_timezone()
    local_incident = timezone.localtime(incident_start)
    dates = _dates(text, local_incident.year)
    masked = _mask(text, [(s, e) for _, s, e in dates])
    day = dates[0][0] if dates else local_incident.date()
    assumed_date = not dates
    results = []

    def moment(d: date, hour: int, minute: int) -> datetime:
        return datetime.combine(d, time(hour % 24, minute), tzinfo=zone) + timedelta(days=hour // 24)

    for clock in _clocks(masked):
        hour, assumed = _resolve_hour(clock, text, incident_start)
        at = moment(day, hour, clock["minute"])
        about = bool(ABOUT.search(text[max(0, clock["start"] - 25) : clock["start"]]))
        results.append({
            "text": text[clock["start"] : clock["end"]], "start": clock["start"], "end": clock["end"],
            "from": at - timedelta(minutes=15 if about else 0), "to": at + timedelta(minutes=15 if about else 0),
            "approximate": about, "assumed_date": assumed_date, "assumed_half_day": assumed,
        })
    if results:
        return results

    part = DAY_PART.search(masked)  # no clock time: a part of the day, if the witness gave one
    if part:
        first, last = DAY_PARTS[part.group(1).lower()]
        return [{
            "text": part.group(0), "start": part.start(), "end": part.end(),
            "from": moment(day, first, 0), "to": moment(day, last, 0) - timedelta(minutes=1),
            "approximate": True, "assumed_date": assumed_date, "assumed_half_day": False,
        }]
    return []


def find_places(spans: list[dict]) -> list[dict]:
    seen, places = set(), []
    for span in sorted(spans, key=lambda s: s["start"]):
        key = span["text"].strip().lower()
        if span["tag"] == "PLACE" and key and key not in seen:
            seen.add(key)
            places.append({"text": span["text"].strip(), "start": span["start"], "end": span["end"]})
    return places[:MAX_PLACES]


def read_facts(text: str, spans: list[dict], incident_start: datetime) -> dict:
    times = find_times(text, incident_start)
    return {
        "times": [{**t, "from": t["from"].isoformat(), "to": t["to"].isoformat()} for t in times],
        "places": find_places(spans),
    }
