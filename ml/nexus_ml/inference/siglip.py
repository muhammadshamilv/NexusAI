"""SigLIP 2 (M3), untrained: turns a picture of a person, or a sentence, into a list of numbers.
A picture and a sentence that fit each other end up with numbers that point the same way.

The model is loaded once per worker and kept. It only runs on the worker, never in the web server.
"""
import os

MODEL = os.environ.get("M3_MODEL", "google/siglip2-base-patch16-224")
_loaded = {}


def _load():
    if not _loaded:
        import torch
        from transformers import AutoModel, AutoProcessor

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        _loaded["device"] = device
        _loaded["model"] = AutoModel.from_pretrained(MODEL).to(device).eval()
        _loaded["processor"] = AutoProcessor.from_pretrained(MODEL)
    return _loaded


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


def embed_images(crops_bgr: list) -> list[list[float]]:
    """One list of numbers per picture (a cut-out person, as read by OpenCV)."""
    import cv2
    import torch
    from PIL import Image

    if not crops_bgr:
        return []
    m = _load()
    images = [Image.fromarray(cv2.cvtColor(c, cv2.COLOR_BGR2RGB)) for c in crops_bgr]
    out = []
    for i in range(0, len(images), 16):  # small batches keep memory low on a laptop
        batch = m["processor"](images=images[i : i + 16], return_tensors="pt").to(m["device"])
        with torch.no_grad():
            out.extend(_unit(m["model"].get_image_features(**batch)).tolist())
    return out


def embed_text(text: str) -> list[float]:
    """SigLIP 2 was trained on lower-case text padded to 64 tokens. Anything else quietly lowers the scores."""
    import torch

    m = _load()
    batch = m["processor"](text=[text.lower()], return_tensors="pt", padding="max_length", max_length=64,
                           truncation=True).to(m["device"])
    with torch.no_grad():
        return _unit(m["model"].get_text_features(**batch))[0].tolist()
