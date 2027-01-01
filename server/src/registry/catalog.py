"""The six models, in plain words: what each one is, where its file is, and the scores measured so far.
The scores come from docs/ and ml/model_cards/. A number that was not measured is not written here."""

from django.conf import settings

REPROCESS = {"people_search"}  # a new picture-search version makes every old embedding useless
RUN_KEYS = ("detector", "colours", "people_search", "statement_reader")  # the models a processing run records


def _score(label: str, value: str) -> dict:
    return {"label": label, "value": value}


def entries() -> list[dict]:
    """Read fresh each time so a changed setting is seen."""
    ranker_file = settings.LINK_RANKER_FILE or None
    return [
        {
            "model": "detector", "code": "M1", "name": "Object detector",
            "job": "Finds people, bags and vehicles in video frames and photos.",
            "base": settings.MODEL_VERSIONS["detector"], "path": settings.M1_WEIGHTS, "file": settings.M1_WEIGHTS.name,
            "scores": [
                _score("Blind test frames, mAP50-95 (pretrained)", "0.165"),
                _score("Blind test frames, mAP50-95 (fine-tuned)", "0.169"),
                _score("Target from the brief", "+0.05, not met (+0.004)"),
            ],
            "card": "Pretrained YOLO, not tuned by us: fine-tuning on 117 hand-labelled frames gained almost nothing, "
                    "so the pretrained model is used. Scores were measured on the small model. Backpacks and handbags are "
                    "rare in the test frames, so their scores are unreliable. It finds things in the picture. It never says who anyone is.",
        },
        {
            "model": "colours", "code": "M2", "name": "Colour reader",
            "job": "Names the colour of a top, trousers, vehicle or bag.",
            "base": "m2 rules 1.0.0 (white/grey fix)", "path": None, "file": "",
            "scores": [_score("Readings a person checked", "48 of 75 right (64%)")],
            "card": "No training: fixed brightness and colour rules on the pixels of the box. Weak in dim light (white read as grey, "
                    "black as grey) and under a strong blue cast. A learned model and white balance were tried and not adopted. "
                    "A person's check always overrides it.",
        },
        {
            "model": "people_search", "code": "M3", "name": "Picture search",
            "job": "Puts a sentence and a picture of a person in the same space so a description can rank people.",
            "base": settings.MODEL_VERSIONS["people_search"], "path": None, "file": "",
            "scores": [
                _score("Right person in top 10 (27 sentences)", "48%"),
                _score("Guessing", "19%"),
                _score("Small, far-away people", "1 of 9 found"),
            ],
            "card": "SigLIP 2 base, used as it comes (fine-tuning was cut: 54 people is too few). Works on people big enough to see "
                    "clothes on. It ranks people who look like a description. It never says who someone is. "
                    "A new version of this model means all evidence must be processed again.",
        },
        {
            "model": "statement_reader", "code": "M4", "name": "Statement reader",
            "job": "Reads a witness statement and tags colours, clothing, vehicles, places, times and actions.",
            "base": settings.MODEL_VERSIONS["statement_reader"], "path": settings.M4_MODEL_DIR, "file": settings.M4_MODEL_DIR.name,
            "scores": [
                _score("Entity F1, human test (150 sentences)", "0.975 (target 0.85)"),
                _score("Entity F1, stress test (77, a development check)", "0.927"),
                _score("Weakest tag", "ACTION, 0.40 on the stress test"),
            ],
            "card": "RoBERTa-base token classifier trained on made-up sentences plus AI-written ones. The human test is mostly "
                    "clothing and colour from one staged scenario, so the other tags are less certain. It describes; it never identifies anyone.",
        },
        {
            "model": "ranker", "code": "M5", "name": "Link ranker",
            "job": "Puts suggested links in order inside one statement, after strength.",
            "base": "m5-lightgbm", "path": ranker_file, "file": settings.LINK_RANKER_FILE and settings.LINK_RANKER_FILE.rsplit("/", 1)[-1] or "",
            "scores": [_score("Trained on", "made-up cases"), _score("Measured on real cases", "not yet")],
            "card": "LightGBM ranker. Strength and the reasons always come from the hand-set rules; this model only orders links of "
                    "equal strength and match. On real footage many of its inputs are empty, so it works as a tie-breaker.",
        },
        {
            "model": "similarity", "code": "M6", "name": "Case similarity",
            "job": "Scores how alike two cases are, from clothing, category, vehicle and setting only.",
            "base": "m6 weights", "path": settings.SIMILARITY_WEIGHTS_FILE, "file": settings.SIMILARITY_WEIGHTS_FILE.rsplit("/", 1)[-1],
            "hand_set": "m6 hand-set",
            "scores": [_score("Trained on", "made-up cases"), _score("Measured on real cases", "not yet")],
            "card": "Five weights over five kinds of likeness. Actions are left out of the score because the site cannot read them yet. "
                    "It is behaviour similarity, not a probability, and it compares fingerprints with no names or evidence in them.",
        },
    ]
