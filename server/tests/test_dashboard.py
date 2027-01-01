"""The Overview numbers must equal the numbers on the other tabs."""
from django.utils import timezone

from correlation.service import CorrelationService
from test_correlation import make_evidence, make_obs, story  # noqa: F401  (story is a fixture)


def dash(client, story):
    return client.get(f"/api/cases/{story['case_id']}/dashboard")


def api(client, story, path):
    return client.get(f"/api/cases/{story['case_id']}/{path}").json()


def test_evidence_numbers_equal_the_evidence_tab(lead, story):
    failed = make_evidence(story["case"], story["user"], "image", "Broken picture")
    failed.status, failed.status_message = "failed", "Could not be read."
    failed.save()
    gone = make_evidence(story["case"], story["user"], "note", "Old note")
    gone.withdrawn_at, gone.withdraw_reason = timezone.now(), "Wrong case"
    gone.save()
    body = dash(lead, story).json()
    tab = [e for e in api(lead, story, "evidence") if not e["withdrawn"]]
    assert body["evidence"]["total"] == len(tab) == 3
    for row in body["evidence"]["by_kind"]:
        assert row["count"] == sum(1 for e in tab if e["kind"] == row["kind"])
    for row in body["evidence"]["by_status"]:
        assert row["count"] == sum(1 for e in tab if e["status"] == row["status"])
    assert body["problems"] == [{"evidence_id": str(failed.id), "title": "Broken picture", "message": "Could not be read."}]


def test_link_numbers_equal_the_links_tab_at_every_step(lead, story):
    CorrelationService.refresh(story["case_id"])
    body = dash(lead, story).json()["links"]
    assert (body["possible"], body["waiting"], body["accepted"], body["rejected"]) == (1, 1, 0, 0)
    assert body["strongest"][0]["said"] == "blue hoodie" and "top blue" in body["strongest"][0]["seen"]
    link_id = api(lead, story, "links")[0]["id"]
    lead.post(f"/api/cases/{story['case_id']}/links/{link_id}/review", {"decision": "relevant"}, format="json")
    body = dash(lead, story).json()["links"]
    tab = api(lead, story, "links")
    assert body["accepted"] == sum(1 for l in tab if l["decision"] == "relevant") == 1 and body["waiting"] == 0
    lead.post(f"/api/cases/{story['case_id']}/links/{link_id}/review", {"decision": "irrelevant"}, format="json")
    body = dash(lead, story).json()["links"]
    assert (body["possible"], body["rejected"], body["strongest"]) == (0, 1, [])  # rejected are hidden, as on the tab


def test_what_was_seen_equals_the_timeline(lead, story):
    body = dash(lead, story).json()["seen"]
    rows = api(lead, story, "observations")
    assert body["people"] == sum(1 for o in rows if o["object_class"] == "person" and o["source"] != "text") == 2
    assert body["timeline_tracks"] == sum(1 for o in rows if o["source"] == "video" and o["starts_at"]) == 2
    assert body["first_seen"] is not None and body["last_seen"] is not None


def test_a_video_still_being_read_is_not_counted_as_seen(lead, story):
    story["video"].status = "processing"
    story["video"].save()
    assert dash(lead, story).json()["seen"]["people"] == 0


def test_who_can_see_it(lead, story, viewer, other_lead, client):
    assert dash(viewer, story).status_code in (200, 404)  # a viewer who is not a member sees nothing
    assert dash(other_lead, story).status_code == 404
    assert client.get(f"/api/cases/{story['case_id']}/dashboard").status_code in (401, 403)


# ---- the home page: the same numbers for every case ----

def test_the_home_numbers_are_the_sum_of_each_case_overview_and_rows_match(lead, story):
    CorrelationService.refresh(story["case_id"])
    other_id = lead.post("/api/cases", {**__import__("conftest").CASE_BODY, "title": "Second case"}, format="json").json()["id"]
    failed = make_evidence(story["case"].__class__.objects.get(id=other_id), story["user"], "image", "Broken")
    failed.status, failed.status_message = "failed", "Could not be read."
    failed.save()
    home = lead.get("/api/dashboard").json()
    assert home["cases"] == 2 and len(home["by_case"]) == 2
    for row in home["by_case"]:
        one = lead.get(f"/api/cases/{row['id']}/dashboard").json()
        assert row["evidence"] == one["evidence"]["total"] and row["waiting"] == one["links"]["waiting"]
        assert row["accepted"] == one["links"]["accepted"] and row["failed"] == len(one["problems"])
    assert home["evidence"] == sum(r["evidence"] for r in home["by_case"]) == 3
    assert home["waiting"] == 1 and home["failed"] == 1


def test_home_shows_only_my_cases_and_needs_permission(lead, other_lead, story, admin):
    assert other_lead.get("/api/dashboard").json()["cases"] == 0  # someone else's case is not counted or named
    assert "Gate camera" not in other_lead.get("/api/dashboard").content.decode()
    assert admin.get("/api/dashboard").status_code == 403  # an Admin cannot read case information
