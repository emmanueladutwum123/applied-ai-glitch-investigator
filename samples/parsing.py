"""Input parsing for the guessing game. Contains a glitch."""


def parse_guess(raw):
    # GLITCH: no validation — crashes on non-numeric input.
    return int(raw)
