from parsing import parse_guess


def test_valid_number():
    assert parse_guess("42") == 42


def test_non_numeric_returns_sentinel():
    assert parse_guess("abc") == -1


def test_empty_returns_sentinel():
    assert parse_guess("") == -1
