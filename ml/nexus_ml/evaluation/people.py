"""Measure clothing reading and search by sentence (M3) on the people you described.

Run on your own computer (it downloads the models once, about 1.5 GB in total):
    uv run --project ml python -m nexus_ml.evaluation.people --data ~/Documents/NexusAI/data/people

It compares SigLIP 2 (the brief's choice) with CLIP, both untrained, and writes results.json with numbers
only. The pictures never leave your computer.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from nexus_ml.evaluation import retrieval

MODELS = {
    "siglip2": "google/siglip2-base-patch16-224",
    "clip": "openai/clip-vit-base-patch16",
}

# Each answer is a few ways of saying it, averaged, so one odd word does not decide.
PROMPTS = {
    "upper_type": {
        "hoodie": ["a person wearing a hoodie", "a person in a hooded sweatshirt"],
        "jacket": ["a person wearing a jacket", "a person in a coat"],
        "shirt": ["a person wearing a shirt", "a person in a t-shirt"],
    },
    "lower_type": {
        "trousers": ["a person wearing long trousers", "a person in jeans"],
        "shorts": ["a person wearing shorts", "a person in short trousers"],
        "skirt_or_dress": ["a person wearing a skirt", "a person wearing a dress"],
    },
    "headwear": {
        "helmet": ["a person wearing a helmet", "a person with a hard hat"],
        "hat": ["a person wearing a cap", "a person wearing a hat"],
        "none": ["a person with bare head", "a person with no hat"],
    },
    "carried": {
        "backpack": ["a person carrying a backpack", "a person with a rucksack on the back"],
        "bag": ["a person carrying a handbag", "a person holding a bag"],
        "none": ["a person carrying nothing", "a person with empty hands"],
    },
}


def load(name: str, device: str):
    import torch  # noqa: F401
    from transformers import AutoModel, AutoProcessor

    model = AutoModel.from_pretrained(MODELS[name]).to(device).eval()
    return model, AutoProcessor.from_pretrained(MODELS[name])


def features_of(output):
    """Newer versions of transformers wrap the answer in an object. Take the numbers out of it."""
    for name in ("image_embeds", "text_embeds", "pooler_output"):
        found = getattr(output, name, None)
        if found is not None:
            return found
    return output


def _unit(x):
    import torch

    return torch.nn.functional.normalize(features_of(x), dim=-1).cpu().numpy()


def embed_texts(name, model, processor, texts, device):
    import torch

    # SigLIP 2 was trained on lower-case text padded to 64 tokens. Anything else quietly lowers the scores.
    texts = [t.lower() for t in texts] if name == "siglip2" else texts
    kwargs = {"padding": "max_length", "max_length": 64} if name == "siglip2" else {"padding": True}
    batch = processor(text=texts, return_tensors="pt", truncation=True, **kwargs).to(device)
    with torch.no_grad():
        return _unit(model.get_text_features(**batch))


def embed_images(model, processor, paths, device):
    import torch
    from PIL import Image

    out = []
    for i in range(0, len(paths), 8):
        images = [Image.open(p).convert("RGB") for p in paths[i : i + 8]]
        batch = processor(images=images, return_tensors="pt").to(device)
        with torch.no_grad():
            out.append(_unit(model.get_image_features(**batch)))
    return np.concatenate(out)


def clothing_scores(name, model, processor, images, rows, device) -> dict:
    report = {}
    for question, options in PROMPTS.items():
        names = list(options)
        class_vectors = []
        for option in names:
            v = embed_texts(name, model, processor, options[option], device).mean(axis=0)
            class_vectors.append(v / np.linalg.norm(v))
        predicted = [names[i] for i in (images @ np.stack(class_vectors).T).argmax(axis=1)]
        known = [(p, r[question]) for p, r in zip(predicted, rows) if r[question] in names]
        if not known:
            continue
        correct = sum(p == t for p, t in known)
        majority = max(sum(t == n for _, t in known) for n in names)
        confusion: dict = {}
        for guess, truth in known:
            confusion.setdefault(truth, {}).setdefault(guess, 0)
            confusion[truth][guess] += 1
        report[question] = {
            "judged": len(known), "right": correct, "always_the_most_common": majority,
            "really_X_said_Y": confusion,
        }
    return report


def breakdown(rows, with_words, found) -> dict:
    """Recall@10 for each video or picture, and for small, medium and large people, so weak spots show."""
    def tally(keys):
        groups: dict = {}
        for key, rank in zip(keys, found):
            g = groups.setdefault(str(key), [0, 0])
            g[0] += 1
            g[1] += rank <= 10
        return {k: {"sentences": a, "in_top_10": b} for k, (a, b) in sorted(groups.items())}

    out = {"by_video": tally([rows[i].get("source", 0) for i in with_words])}
    heights = [rows[i].get("pixels_high") for i in with_words]
    if all(h is not None for h in heights) and heights:
        low, high = np.percentile(heights, [33, 66])
        out["by_person_size"] = tally(["small" if h <= low else "large" if h > high else "medium" for h in heights])
        out["size_limits_pixels_high"] = [round(float(low)), round(float(high))]
    return out


def search_scores(name, model, processor, images, rows, device) -> dict:
    with_words = [i for i, r in enumerate(rows) if r["sentence"].strip()]
    if len(with_words) < 3:
        return {"note": "Too few sentences to measure search."}
    sentences = [rows[i]["sentence"] for i in with_words]
    text = embed_texts(name, model, processor, sentences, device)
    scores = text @ images.T  # every sentence against every one of the people (with or without a sentence)
    right = [{i} | {j for j in range(len(rows)) if rows[j]["sentence"].strip().lower() == rows[i]["sentence"].strip().lower()} for i in with_words]
    found = retrieval.ranks(scores, right)
    n = images.shape[0]
    return {
        "by_group": breakdown(rows, with_words, found),
        "sentences": len(sentences), "pictures": n,
        "recall@1": retrieval.recall_at(found, 1), "recall@5": retrieval.recall_at(found, 5),
        "recall@10": retrieval.recall_at(found, 10), "mrr": retrieval.mean_reciprocal_rank(found),
        "chance_recall@1": retrieval.chance_recall_at(n, 1), "chance_recall@10": retrieval.chance_recall_at(n, 10),
    }


def main():
    import torch

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    args = parser.parse_args()
    data = Path(args.data).expanduser()
    rows = json.loads((data / "labels.json").read_text())["rows"]
    paths = [data / "crops" / r["crop"] for r in rows]
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    results = {"people": len(rows), "models": {}}
    for name in MODELS:
        print(f"Loading {name} (the first time this downloads it)...")
        model, processor = load(name, device)
        images = embed_images(model, processor, paths, device)
        results["models"][name] = {
            "clothing": clothing_scores(name, model, processor, images, rows, device),
            "search": search_scores(name, model, processor, images, rows, device),
        }
        del model
    (data / "results.json").write_text(json.dumps(results, indent=1))
    print(json.dumps(results, indent=1))
    print(f"\nWrote {data / 'results.json'}")


if __name__ == "__main__":
    main()
