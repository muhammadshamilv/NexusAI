"""Pick a FRESH test set for M1 and prepare it for blind hand-labelling.

Frames come only from the test cameras (never used for training), are not the old test frames,
and are at least GAP seconds away from them and from each other. No model boxes are written:
you draw every box yourself.

  uv run --project ml python ml/nexus_ml/m1/make_fresh_test.py

Writes ml/data/meva/dataset/images/fresh/*.jpg
       ml/data/meva/labelstudio/tasks_fresh.json
       ml/data/meva/fresh_selected.csv
The frames are chosen two ways: where the pretrained model saw a possible bag (at low confidence),
and crowded frames chosen whether or not it saw a bag, so bags the model misses still appear.
"""
import argparse, csv, json, math, os, shutil
from collections import defaultdict

ROOT = "ml/data/meva"


def second(name):
    return int(name.rsplit("_", 1)[1])


def pick(rows, k, gap, taken):
    """k frames spread through time, each at least gap seconds from anything in `taken` (a list of (camera, second))."""
    rows = sorted(rows, key=lambda r: second(r["frame"]))
    if not rows or k <= 0:
        return []
    want = [rows[round(i * (len(rows) - 1) / max(k - 1, 1))] for i in range(min(k, len(rows)))]
    out = []
    for r in want + rows:  # evenly spaced first, then fill from the rest
        if len(out) >= k:
            break
        s = second(r["frame"])
        if r in out or any(c == r["camera"] and abs(s - t) < gap for c, t in taken):
            continue
        out.append(r)
        taken.append((r["camera"], s))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bag", type=int, default=24, help="frames where the model saw a possible bag")
    ap.add_argument("--other", type=int, default=16, help="crowded frames, bag or not")
    ap.add_argument("--gap", type=int, default=10, help="minimum seconds between chosen frames")
    a = ap.parse_args()

    old = {(r["camera"], second(r["frame"])) for r in csv.DictReader(open(f"{ROOT}/selected.csv")) if r["split"] == "test"}
    by_cam = defaultdict(list)
    for r in csv.DictReader(open(f"{ROOT}/detections_summary.csv")):
        if r["split"] == "test":
            by_cam[r["camera"]].append(r)
    taken = list(old)
    cams = sorted(by_cam)
    chosen = []
    for kind, total, test in (("bag", a.bag, lambda r: int(r["backpack"]) + int(r["handbag"]) + int(r["suitcase"]) > 0),
                              ("crowd", a.other, lambda r: int(r["person"]) >= 2)):
        for i, cam in enumerate(cams):
            share = total // len(cams) + (1 if i < total % len(cams) else 0)
            pool = [r for r in by_cam[cam] if test(r) and r["frame"] not in {x[0]["frame"] for x in chosen}]
            chosen += [(r, kind) for r in pick(pool, share, a.gap, taken)]

    img_dir = f"{ROOT}/dataset/images/fresh"
    os.makedirs(img_dir, exist_ok=True)
    tasks = []
    for r, kind in chosen:
        name = r["frame"]
        shutil.copy(f"{ROOT}/frames/test/{r['camera']}/{name}.jpg", f"{img_dir}/{name}.jpg")
        tasks.append({"data": {"image": f"/data/local-files/?d=dataset/images/fresh/{name}.jpg", "split": "fresh", "frame": name}})
    os.makedirs(f"{ROOT}/labelstudio", exist_ok=True)
    json.dump(tasks, open(f"{ROOT}/labelstudio/tasks_fresh.json", "w"))
    with open(f"{ROOT}/fresh_selected.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["camera", "frame", "picked_because"])
        w.writerows([[r["camera"], r["frame"], k] for r, k in chosen])
    per = defaultdict(int)
    for r, k in chosen:
        per[(r["camera"], k)] += 1
    for (cam, k), n in sorted(per.items()):
        print(f"  {cam:14s} {k:6s} {n}")
    print(f"\n{len(chosen)} frames -> {img_dir}\nLabel Studio tasks -> {ROOT}/labelstudio/tasks_fresh.json")


if __name__ == "__main__":
    main()
