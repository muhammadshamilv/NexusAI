"""Find a checked item again after its evidence was read again.

Reading the same video again gives new observation rows, so a check would lose its item. Each check
therefore remembers roughly when and where its item was. After a re-read, the new item that was at the
same place at the same time gets the check back.
"""

def fingerprint(box: dict | None) -> dict:
    """{"start", "end", "box": [x1, y1, x2, y2] as fractions of the frame}, from an observation's box."""
    if not box or not box.get("width") or not box.get("height"):
        return {}
    w, h = box["width"], box["height"]
    if box.get("samples"):
        area = lambda s: (s[3] - s[1]) * (s[4] - s[2])
        s = max(box["samples"], key=area)
        x1, y1, x2, y2 = s[1], s[2], s[3], s[4]
    elif box.get("x1") is not None:
        x1, y1, x2, y2 = box["x1"], box.get("y1", 0), box.get("x2", 0), box.get("y2", 0)
    else:
        return {}
    out = {"box": [round(x1 / w, 4), round(y1 / h, 4), round(x2 / w, 4), round(y2 / h, 4)]}
    if box.get("video_start") is not None:
        out["start"], out["end"] = box["video_start"], box.get("video_end", box["video_start"])
    return out


def overlap(a: list, b: list) -> float:
    """Intersection over union of two boxes."""
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def same_place(old: dict, new: dict) -> float:
    """0 if these are not the same item, otherwise how well they match (higher is better)."""
    if not old.get("box") or not new.get("box"):
        return 0.0
    if "start" in old and "start" in new and abs(old["start"] - new["start"]) > 1.0:
        return 0.0
    score = overlap(old["box"], new["box"])
    return score if score >= 0.5 else 0.0
