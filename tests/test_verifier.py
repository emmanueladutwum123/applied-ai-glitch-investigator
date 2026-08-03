"""Tests for the sandboxed test oracle."""
from investigator.verifier import run_tests

MODULE_OK = "def add(a, b):\n    return a + b\n"
MODULE_BAD = "def add(a, b):\n    return a - b\n"
TESTS = ("from m import add\n"
         "def test_add():\n    assert add(2, 3) == 5\n")


def test_passing_module():
    res = run_tests(MODULE_OK, "m", TESTS)
    assert res.passed
    assert res.total == 1
    assert res.failures == 0


def test_failing_module():
    res = run_tests(MODULE_BAD, "m", TESTS)
    assert not res.passed
    assert res.failures == 1


def test_unparseable_candidate_rejected():
    res = run_tests("def add(:\n", "m", TESTS)
    assert not res.passed
    assert "parse" in res.detail
