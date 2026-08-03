"""Tests for the mutation-based repair operators."""
import ast

from investigator import mutations


def _parses(src: str) -> bool:
    try:
        ast.parse(src)
        return True
    except SyntaxError:
        return False


def test_swap_comparisons_flips_direction():
    src = "def f(a, b):\n    return a < b\n"
    cands = mutations.swap_comparisons(src)
    assert any("a > b" in c.source for c in cands)
    assert all(_parses(c.source) for c in cands)


def test_swap_string_literals_swaps_pair():
    src = 'def f():\n    return ("Too High", "Too Low")\n'
    cands = mutations.swap_string_literals(src)
    joined = [c.source for c in cands]
    assert any('"Too Low", "Too High"' in s.replace("'", '"') for s in joined)


def test_off_by_one_generates_plus_minus():
    src = "def f():\n    return 5\n"
    cands = mutations.off_by_one(src)
    values = {c.source for c in cands}
    assert any("return 6" in s for s in values)
    assert any("return 4" in s for s in values)


def test_flip_boundaries_strictness():
    src = "def f(a, b):\n    return a < b\n"
    cands = mutations.flip_boundaries(src)
    assert any("a <= b" in c.source for c in cands)


def test_augment_assignment():
    src = "def f(xs):\n    total = 0\n    for x in xs:\n        total = x\n    return total\n"
    cands = mutations.augment_assignment(src)
    assert any("total += x" in c.source for c in cands)


def test_guard_int_cast_wraps_body():
    src = "def parse(raw):\n    return int(raw)\n"
    cands = mutations.guard_int_cast(src)
    assert len(cands) == 1
    assert "try:" in cands[0].source
    assert "except" in cands[0].source
    assert _parses(cands[0].source)


def test_guard_int_cast_skips_functions_without_int():
    src = "def f(x):\n    return x + 1\n"
    assert mutations.guard_int_cast(src) == []
