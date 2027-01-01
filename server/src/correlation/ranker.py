"""The trained evidence ranker (M5) on the server.

M5 is a LightGBM model saved by `ml/nexus_ml/m5/train_ranker.py` as a plain text file. This file reads that
text file and adds up its trees in plain Python, so the server does not need the LightGBM library (which
needs extra system files on a Mac). It is checked against the real LightGBM in the tests.

What M5 does here: it puts the suggested links in order. It does NOT decide Strong / Moderate / Weak (those
come from the rules in finder.py, which were tested on real clips) and it does not write the reasons (they
come from the comparison values). If the file is missing or cannot be read, the hand-set baseline is used."""
import hashlib
import math
from pathlib import Path

# The order the model was trained with. Must match ml/nexus_ml/m5/features.py FEATURES.
FEATURES = [
    "visual_similarity", "text_similarity", "class_match", "upper_match", "lower_match", "carried_match",
    "headwear_match", "vehicle_colour_match", "attributes_compared", "time_closeness", "place_closeness",
    "direction_match", "detection_confidence", "crop_height", "track_seconds", "witness_uncertain",
]
ZERO = 1e-35  # LightGBM treats anything this close to 0 as zero
NAN = float("nan")


class Tree:
    def __init__(self, fields: dict[str, str]):
        self.leaves = [float(v) for v in fields["leaf_value"].split()]
        if "split_feature" not in fields:  # a tree with a single leaf
            self.feature = self.threshold = self.kind = self.left = self.right = []
            return
        self.feature = [int(v) for v in fields["split_feature"].split()]
        self.threshold = [float(v) for v in fields["threshold"].split()]
        self.kind = [int(v) for v in fields["decision_type"].split()]
        self.left = [int(v) for v in fields["left_child"].split()]
        self.right = [int(v) for v in fields["right_child"].split()]

    def predict(self, row: list[float]) -> float:
        if not self.feature:
            return self.leaves[0]
        node = 0
        while node >= 0:
            value, kind = row[self.feature[node]], self.kind[node]
            if kind & 1:
                raise ValueError("categorical splits are not supported")
            missing_type = (kind >> 2) & 3  # 0 none, 1 zero, 2 NaN
            if math.isnan(value) and missing_type != 2:
                value = 0.0
            if (missing_type == 1 and abs(value) <= ZERO) or (missing_type == 2 and math.isnan(value)):
                node = self.left[node] if kind & 2 else self.right[node]
            else:
                node = self.left[node] if value <= self.threshold[node] else self.right[node]
        return self.leaves[~node]


class Ranker:
    def __init__(self, text: str, sha256: str):
        self.trees: list[Tree] = []
        header: dict[str, str] = {}
        current: dict[str, str] | None = None
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("Tree="):
                current = {}
                self.trees.append(current)  # filled in below
            elif line.startswith("end of trees"):
                current = None
            elif "=" in line:
                key, _, value = line.partition("=")
                (header if current is None else current)[key] = value
        if header.get("objective", "").split()[0] != "lambdarank":
            raise ValueError("this is not a lambdarank model")
        if len(header["feature_names"].split()) != len(FEATURES) or int(header["max_feature_idx"]) != len(FEATURES) - 1:
            raise ValueError("the model was trained with different comparison values than this server uses")
        self.trees = [Tree(fields) for fields in self.trees]
        self.version = f"m5-lightgbm {sha256[:8]}"
        self.sha256 = sha256

    def score(self, row: list[float]) -> float:
        return sum(tree.predict(row) for tree in self.trees)

    def score_values(self, values: dict) -> float:
        return self.score(row_from_values(values))


def row_from_values(values: dict) -> list[float]:
    """The comparison values a link was made from (finder.compare) as the 16 numbers M5 expects. What the
    server cannot work out yet (picture closeness, place, direction, crop size) is left empty, which
    LightGBM understands as "unknown"."""
    def get(name):
        value = values.get(name)
        return NAN if value is None else float(value)

    row = {name: NAN for name in FEATURES}
    for name in ("class_match", "upper_match", "lower_match", "carried_match", "vehicle_colour_match",
                 "attributes_compared", "time_closeness", "witness_uncertain"):
        row[name] = get(name)
    row["detection_confidence"] = get("detection_confidence")
    return [row[name] for name in FEATURES]


_loaded: dict[str, Ranker | None] = {}


def load(path) -> Ranker | None:
    """The ranker for this weights file, or None (and the baseline is used) if it is missing or unreadable."""
    path = Path(path)
    key = str(path)
    if key not in _loaded:
        try:
            data = path.read_bytes()
            _loaded[key] = Ranker(data.decode(), hashlib.sha256(data).hexdigest())
        except (OSError, ValueError, KeyError, IndexError):
            _loaded[key] = None
    return _loaded[key]
