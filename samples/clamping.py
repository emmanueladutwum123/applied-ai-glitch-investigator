"""Bound a value to a range. This module is CORRECT (no glitch) — it exercises
the investigator's 'nothing to fix' path."""


def clamp(value, low, high):
    if value < low:
        return low
    if value > high:
        return high
    return value
