from scoring import tally_points


def test_accumulates_across_rounds():
    assert tally_points([1, 2, 3]) == 6


def test_single_round():
    assert tally_points([5]) == 5


def test_no_rounds():
    assert tally_points([]) == 0
