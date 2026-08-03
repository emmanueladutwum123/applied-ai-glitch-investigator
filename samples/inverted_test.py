from inverted import check_guess


def test_known_low_reports_low():
    assert check_guess(10, 50) == "Too Low"


def test_known_high_reports_high():
    assert check_guess(90, 50) == "Too High"


def test_exact_match():
    assert check_guess(50, 50) == "Correct"
