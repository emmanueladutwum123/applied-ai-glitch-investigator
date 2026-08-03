"""Attempt-limit check for the guessing game. Contains a glitch."""


def is_winning_attempt(attempt, max_attempts):
    # GLITCH: the final allowed attempt never counts as a win.
    return attempt < max_attempts
