"""Guessing-game hint logic. Contains a glitch."""


def check_guess(guess, secret):
    # GLITCH: the hint direction is backwards.
    if guess < secret:
        return "Too High"
    elif guess > secret:
        return "Too Low"
    return "Correct"
