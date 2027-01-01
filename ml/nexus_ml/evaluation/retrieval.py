"""Measuring search: for each sentence, where does the right picture land in the ranking?

Pure numpy, so it is tested without any model. A sentence can have several right pictures (two people
described with the same words are both correct), so "right" is a set.
"""
import numpy as np


def ranks(scores: np.ndarray, right: list[set[int]]) -> list[int]:
    """scores: (n_sentences, n_pictures), higher is closer. right[i]: pictures that are correct for sentence i.
    Returns, for each sentence, the position (1 = top) of its best-placed right picture."""
    out = []
    for row, ok in zip(scores, right):
        order = np.argsort(-row, kind="stable")
        position = {int(p): i + 1 for i, p in enumerate(order)}
        out.append(min(position[p] for p in ok))
    return out


def recall_at(rank_list: list[int], k: int) -> float:
    return float(np.mean([r <= k for r in rank_list])) if rank_list else 0.0


def mean_reciprocal_rank(rank_list: list[int]) -> float:
    return float(np.mean([1.0 / r for r in rank_list])) if rank_list else 0.0


def chance_recall_at(n_pictures: int, k: int) -> float:
    """What guessing would score, so a number can be judged against it."""
    return min(1.0, k / n_pictures) if n_pictures else 0.0


def right_sets(sentences: list[str]) -> list[set[int]]:
    """Picture i is right for sentence i, and for any other picture described with the same words."""
    norm = [" ".join(s.lower().split()) for s in sentences]
    return [{j for j, t in enumerate(norm) if t == norm[i]} for i in range(len(norm))]
