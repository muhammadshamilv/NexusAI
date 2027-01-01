import numpy as np

from nexus_ml.evaluation import retrieval as r


def test_perfect_search_puts_every_right_picture_first():
    scores = np.eye(4)
    ranks = r.ranks(scores, [{0}, {1}, {2}, {3}])
    assert ranks == [1, 1, 1, 1] and r.recall_at(ranks, 1) == 1.0 and r.mean_reciprocal_rank(ranks) == 1.0


def test_a_wrong_first_pick_counts_the_true_position():
    scores = np.array([[0.1, 0.9, 0.5], [0.2, 0.9, 0.1]])
    ranks = r.ranks(scores, [{0}, {1}])
    assert ranks == [3, 1]
    assert r.recall_at(ranks, 1) == 0.5 and r.recall_at(ranks, 3) == 1.0
    assert abs(r.mean_reciprocal_rank(ranks) - (1 / 3 + 1) / 2) < 1e-9


def test_two_pictures_with_the_same_words_are_both_right():
    sets = r.right_sets(["A man in a  Blue hoodie", "a man in a blue hoodie", "a woman in red"])
    assert sets == [{0, 1}, {0, 1}, {2}]
    assert r.ranks(np.array([[0.1, 0.9, 0.0]]), [{0, 1}]) == [1]


def test_chance_level_is_the_fair_yardstick():
    assert r.chance_recall_at(40, 10) == 0.25 and r.chance_recall_at(5, 10) == 1.0
