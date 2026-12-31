"""M4 statement reader: text in, tagged spans out. Knows nothing about Django or the database.

    spans = extract_spans("He wore a blue hoodie.", "ml/weights/m4_model")

Each span has a tag (PERSON, COLOUR, CLOTHING, OBJECT, VEHICLE, PLACE, TIME, ACTION), the exact words,
the character positions in the text, and a confidence (0 to 1). It never identifies anyone.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

# The same word splitting the model was trained on (see data/synthetic_statements.py).
WORD = re.compile(r"[\w:'-]+|[^\w\s]")
SENTENCE_END = re.compile(r"[.!?;\n]+")
MAX_WORDS = 100  # the model was trained on short sentences (128 pieces at most)


@dataclass(frozen=True)
class Span:
    tag: str
    text: str
    start: int  # character position in the original text
    end: int
    confidence: float


@lru_cache(maxsize=1)
def _load(model_dir: str):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir, add_prefix_space=True)
    model = AutoModelForTokenClassification.from_pretrained(model_dir)
    model.eval()
    torch.set_num_threads(max(1, torch.get_num_threads()))
    return tokenizer, model


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Character ranges of sentences (and long ones cut into pieces the model can read)."""
    ranges, start = [], 0
    for match in list(SENTENCE_END.finditer(text)) + [None]:
        end = match.end() if match else len(text)
        if text[start:end].strip():
            ranges.append((start, end))
        start = end
    pieces = []
    for start, end in ranges:
        words = list(WORD.finditer(text, start, end))
        for i in range(0, len(words), MAX_WORDS):
            chunk = words[i : i + MAX_WORDS]
            pieces.append((chunk[0].start(), chunk[-1].end()))
    return pieces


def extract_spans(text: str, model_dir: str) -> list[Span]:
    import torch

    tokenizer, model = _load(str(model_dir))
    id2label = model.config.id2label
    spans: list[Span] = []

    for start, end in split_sentences(text):
        words = list(WORD.finditer(text, start, end))
        if not words:
            continue
        encoded = tokenizer([w.group() for w in words], is_split_into_words=True,
                            truncation=True, max_length=128, return_tensors="pt")
        with torch.no_grad():
            probabilities = torch.softmax(model(**encoded).logits[0], dim=-1)
        word_ids = encoded.word_ids()
        tags: list[tuple[str, float]] = [("O", 0.0)] * len(words)
        previous = None
        for position, word_id in enumerate(word_ids):
            if word_id is not None and word_id != previous:  # the first piece of each word
                best = int(probabilities[position].argmax())
                tags[word_id] = (id2label[best], float(probabilities[position][best]))
            previous = word_id

        spans.extend(spans_from_tags(text, words, tags))
    return spans


def spans_from_tags(text: str, words: list, tags: list[tuple[str, float]]) -> list[Span]:
    """Join B-/I- word tags into spans. Pure function, so it can be tested without the model."""
    spans: list[Span] = []
    current = None  # [tag, first_word_index, last_word_index, [confidences]]
    for index, (label, confidence) in enumerate(tags):
        prefix, _, tag = label.partition("-")
        if prefix == "B" or (prefix == "I" and (current is None or current[0] != tag)):
            if current:
                spans.append(_close(text, words, current))
            current = [tag, index, index, [confidence]]
        elif prefix == "I":
            current[2] = index
            current[3].append(confidence)
        else:
            if current:
                spans.append(_close(text, words, current))
            current = None
    if current:
        spans.append(_close(text, words, current))
    return spans


def _close(text, words, current) -> Span:
    tag, first, last, confidences = current
    start, end = words[first].start(), words[last].end()
    return Span(tag, text[start:end], start, end, round(sum(confidences) / len(confidences), 3))
