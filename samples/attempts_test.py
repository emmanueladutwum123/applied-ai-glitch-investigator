from attempts import is_winning_attempt


def test_last_attempt_still_counts():
    assert is_winning_attempt(5, 5) is True


def test_within_limit():
    assert is_winning_attempt(3, 5) is True


def test_over_limit():
    assert is_winning_attempt(6, 5) is False
