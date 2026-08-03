from history import record_guess


def test_each_call_starts_fresh():
    assert record_guess(1) == [1]
    # With the shared mutable default this returns [1, 2] and fails.
    assert record_guess(2) == [2]
