"""The scoring steps of the model comparison, tested with made-up embeddings (no model download)."""
import numpy as np

from nexus_ml.evaluation import people


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def test_clothing_and_search_scores_on_made_up_embeddings(monkeypatch):
    axis = {"hoodie": [1, 0, 0], "jacket": [0, 1, 0], "shirt": [0, 0, 1]}

    def fake_texts(name, model, processor, texts, device):
        out = []
        for t in texts:
            hit = next((k for k in axis if k in t or (k == "hoodie" and "hooded" in t)), None)
            out.append(unit(axis[hit] if hit else [1, 1, 1]))
        return np.stack(out)

    monkeypatch.setattr(people, "embed_texts", fake_texts)
    images = np.stack([unit([1, 0.1, 0]), unit([0.1, 1, 0]), unit([0.1, 0.2, 1])])
    rows = [
        {"upper_type": "hoodie", "lower_type": "unknown", "carried": "unknown", "headwear": "unknown", "sentence": "a hoodie"},
        {"upper_type": "jacket", "lower_type": "unknown", "carried": "unknown", "headwear": "unknown", "sentence": "a jacket"},
        {"upper_type": "shirt", "lower_type": "unknown", "carried": "unknown", "headwear": "unknown", "sentence": "a shirt"},
    ]
    clothing = people.clothing_scores("clip", None, None, images, rows, "cpu")
    upper = clothing["upper_type"]
    assert (upper["judged"], upper["right"], upper["always_the_most_common"]) == (3, 3, 1)
    assert upper["really_X_said_Y"]["hoodie"] == {"hoodie": 1}
    assert "lower_type" not in clothing  # everything "can't tell" is left out, never counted
    found = people.search_scores("clip", None, None, images, rows, "cpu")
    assert found["recall@1"] == 1.0 and found["pictures"] == 3 and found["sentences"] == 3


def test_features_are_taken_out_of_a_wrapped_answer():
    class Wrapped:
        pooler_output = "the numbers"
        image_embeds = None

    assert people.features_of(Wrapped()) == "the numbers"
    assert people.features_of("already numbers") == "already numbers"


def test_breakdown_shows_weak_spots_by_video_and_size():
    rows = [{"source": 0, "pixels_high": 40}, {"source": 0, "pixels_high": 200}, {"source": 1, "pixels_high": 120}]
    out = people.breakdown(rows, [0, 1, 2], [3, 20, 1])
    assert out["by_video"] == {"0": {"sentences": 2, "in_top_10": 1}, "1": {"sentences": 1, "in_top_10": 1}}
    assert out["by_person_size"]["small"]["in_top_10"] == 1 and out["by_person_size"]["large"]["in_top_10"] == 0
