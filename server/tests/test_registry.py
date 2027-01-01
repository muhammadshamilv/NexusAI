"""Model versions: one active per model (the database insists), a changed file is refused, and every run records the versions."""
import pytest
from django.db import IntegrityError, transaction

from activity.models import ActivityLog
from conftest import CASE_BODY
from observations.models import Observation
from processing import inference
from processing.models import ProcessingRun
from processing.mutation import ProcessingMutationService
from processing.utils import failure_sentence
from registry import catalog
from registry.models import ModelVersion
from registry.mutation import RegistryMutationService
from registry.utils import ModelFileChanged, NeedsConfirmation, assert_intact, file_state, hash_of, is_intact


@pytest.fixture
def files(settings, tmp_path):
    """Small stand-in model files, so no real model is needed."""
    weights = tmp_path / "yolo.pt"
    weights.write_bytes(b"detector-1")
    m4 = tmp_path / "m4_model"
    m4.mkdir()
    (m4 / "model.bin").write_bytes(b"reader-1")
    (m4 / "config.json").write_text("{}")
    ranker = tmp_path / "ranker.txt"
    ranker.write_text("ranker-1")
    m6 = tmp_path / "m6.json"
    m6.write_text('{"weights": [0.3, 0.25, 0.2, 0.15, 0.1]}')
    settings.M1_WEIGHTS, settings.M4_MODEL_DIR = weights, m4
    settings.LINK_RANKER_FILE, settings.SIMILARITY_WEIGHTS_FILE = str(ranker), str(m6)
    return {"weights": weights, "m4": m4, "ranker": ranker, "m6": m6}


def active(model):
    return ModelVersion.objects.get(model=model, active=True)


def test_registering_makes_one_active_version_of_each_of_the_six_models(db, files):
    changes = RegistryMutationService.register_current(None)
    assert len(changes) == 6
    assert sorted(ModelVersion.objects.values_list("model", flat=True)) == sorted(e["model"] for e in catalog.entries())
    assert all(v.active for v in ModelVersion.objects.all())
    assert active("detector").file_hash == hash_of(files["weights"])
    assert active("colours").file_hash == "" and active("colours").file == ""  # the colour reader is rules, no file
    assert active("detector").scores and active("detector").card  # scores and the card are kept with the version


def test_registering_again_changes_nothing(db, files):
    RegistryMutationService.register_current(None)
    assert RegistryMutationService.register_current(None) == []
    assert ModelVersion.objects.count() == 6


def test_the_database_itself_refuses_a_second_active_version(db, files):
    RegistryMutationService.register_current(None)
    with pytest.raises(IntegrityError), transaction.atomic():
        ModelVersion.objects.create(model="detector", version="another", active=True)


def test_a_changed_file_is_refused_until_the_new_one_is_registered(db, files):
    RegistryMutationService.register_current(None)
    first = active("detector").version
    assert file_state("detector", files["weights"]) == "ok"
    files["weights"].write_bytes(b"detector-2")
    assert file_state("detector", files["weights"]) == "changed"
    with pytest.raises(ModelFileChanged) as error:
        assert_intact("detector", files["weights"], "object detector (M1)")
    assert first in str(error.value) and "register" in str(error.value)
    assert failure_sentence(error.value) == str(error.value)  # the evidence shows this sentence, not a vague one

    [change] = RegistryMutationService.register_current(None)
    assert change["model"] == "M1" and change["from"] == first and change["to"] != first
    assert active("detector").version == change["to"]
    assert ModelVersion.objects.filter(model="detector").count() == 2 and ModelVersion.objects.filter(model="detector", active=True).count() == 1
    assert_intact("detector", files["weights"], "object detector (M1)")  # fine again


def test_a_missing_file_is_refused_too_and_an_unregistered_model_is_not_checked(db, files):
    assert_intact("detector", files["weights"], "object detector (M1)")  # nothing registered yet: no check
    RegistryMutationService.register_current(None)
    files["weights"].unlink()
    assert file_state("detector", files["weights"]) == "missing"
    with pytest.raises(ModelFileChanged):
        assert_intact("detector", files["weights"], "object detector (M1)")


def test_the_real_reading_functions_stop_on_a_changed_file_before_loading_anything(db, files):
    RegistryMutationService.register_current(None)
    (files["m4"] / "model.bin").write_bytes(b"reader-2")
    with pytest.raises(ModelFileChanged):
        inference.read_statement("A man in a blue hoodie")
    files["weights"].write_bytes(b"detector-2")
    with pytest.raises(ModelFileChanged):
        inference.detect_picture("x.png")


def test_a_changed_ranker_or_weights_file_is_not_trusted_and_the_site_falls_back(db, files):
    RegistryMutationService.register_current(None)
    assert is_intact("ranker", str(files["ranker"])) and is_intact("similarity", str(files["m6"]))
    files["ranker"].write_text("ranker-2")
    files["m6"].write_text("{}")
    assert not is_intact("ranker", str(files["ranker"])) and not is_intact("similarity", str(files["m6"]))


def test_a_folder_is_hashed_by_every_file_in_it(tmp_path):
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "a").write_bytes(b"1")
    first = hash_of(folder)
    (folder / "b").write_bytes(b"2")
    assert hash_of(folder) != first and hash_of(tmp_path / "nothing") == ""


def test_a_new_picture_search_version_needs_a_confirm_and_explains_why(db, files, settings):
    RegistryMutationService.register_current(None)
    settings.MODEL_VERSIONS = {**settings.MODEL_VERSIONS, "people_search": "m3 some-other-model"}
    with pytest.raises(NeedsConfirmation) as error:
        RegistryMutationService.register_current(None)
    assert "processed again" in str(error.value.detail)
    assert active("people_search").version != "m3 some-other-model"  # nothing changed without the confirm
    RegistryMutationService.register_current(None, confirm=True)
    assert active("people_search").version == "m3 some-other-model"


def test_only_an_admin_can_see_or_change_model_versions(admin, lead, viewer):
    for client in (lead, viewer):
        assert client.get("/api/model-versions").status_code == 403
        assert client.post("/api/model-versions/register", {}, format="json").status_code == 403
    assert admin.get("/api/model-versions").status_code == 200


def test_the_list_says_what_each_model_is_and_whether_its_file_is_the_registered_one(admin, files):
    before = admin.get("/api/model-versions").json()
    assert [m["code"] for m in before["models"]] == ["M1", "M2", "M3", "M4", "M5", "M6"]
    assert all(m["active"] is None and m["state"] == "not_registered" for m in before["models"])
    after = admin.post("/api/model-versions/register", {}, format="json").json()
    states = {m["code"]: m["state"] for m in after["models"]}
    assert states == {"M1": "ok", "M2": "no_file", "M3": "no_file", "M4": "ok", "M5": "ok", "M6": "ok"}
    assert {m["code"] for m in after["models"] if m["needs_reprocess"]} == {"M3"}
    files["ranker"].write_text("changed")
    assert {m["code"]: m["state"] for m in admin.get("/api/model-versions").json()["models"]}["M5"] == "changed"
    assert ActivityLog.objects.filter(action="model.registered").count() == 6


def test_an_older_version_can_be_made_active_again_and_the_embedder_asks_first(admin, files, settings):
    admin.post("/api/model-versions/register", {}, format="json")
    files["weights"].write_bytes(b"detector-2")
    admin.post("/api/model-versions/register", {}, format="json")
    [old] = [m["older"] for m in admin.get("/api/model-versions").json()["models"] if m["code"] == "M1"][0]
    assert admin.post(f"/api/model-versions/{old['id']}/activate", {}, format="json").status_code == 200
    assert active("detector").id == old["id"] and ModelVersion.objects.filter(model="detector", active=True).count() == 1

    settings.MODEL_VERSIONS = {**settings.MODEL_VERSIONS, "people_search": "m3 some-other-model"}
    admin.post("/api/model-versions/register", {"confirm": True}, format="json")
    [older_embedder] = [m["older"] for m in admin.get("/api/model-versions").json()["models"] if m["code"] == "M3"][0]
    refused = admin.post(f"/api/model-versions/{older_embedder['id']}/activate", {}, format="json")
    assert refused.status_code == 409 and "processed again" in refused.json()["detail"]
    assert admin.post(f"/api/model-versions/{older_embedder['id']}/activate", {"confirm": True}, format="json").status_code == 200


def test_every_new_run_records_the_registered_versions_so_observations_can_be_traced(lead, admin, files, monkeypatch):
    monkeypatch.setattr(inference, "read_statement", lambda text: [])
    admin.post("/api/model-versions/register", {}, format="json")
    case_id = lead.post("/api/cases", CASE_BODY, format="json").json()["id"]
    item = lead.post(f"/api/cases/{case_id}/evidence",
                     {"kind": "statement", "title": "S1", "text": "He wore a blue hoodie", "witness_label": "Witness 1"}, format="json").json()
    monkeypatch.setattr(inference, "read_statement", lambda text: [
        {"tag": "COLOUR", "text": "blue", "start": 11, "end": 15, "confidence": 0.9},
        {"tag": "CLOTHING", "text": "hoodie", "start": 16, "end": 22, "confidence": 0.9}])
    ProcessingMutationService.process(item["id"])
    run = ProcessingRun.objects.filter(evidence_id=item["id"]).latest("started_at")
    assert run.model_versions["statement_reader"] == active("statement_reader").version  # with the file's hash in it
    assert run.model_versions["detector"] == active("detector").version
    assert Observation.objects.filter(evidence_id=item["id"]).exists()
    trace = admin.get("/api/model-versions").json()["trace"]
    assert trace["observations"] >= 1 and trace["traced"] == trace["observations"]
