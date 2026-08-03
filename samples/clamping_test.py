from clamping import clamp


def test_below_range():
    assert clamp(-5, 0, 100) == 0


def test_above_range():
    assert clamp(150, 0, 100) == 100


def test_in_range():
    assert clamp(42, 0, 100) == 42
