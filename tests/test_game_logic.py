import pytest
from logic_utils import check_guess, parse_guess

def test_check_guess_low():
    assert check_guess(40, 50) == "Too Low"

def test_check_guess_high():
    assert check_guess(60, 50) == "Too High"

def test_check_guess_correct():
    assert check_guess(50, 50) == "Correct"

def test_parse_guess_invalid():
    assert parse_guess("abc") == -1
