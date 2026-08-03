"""Guess-history recorder. Contains a *structural* glitch that the investigator
diagnoses but deliberately will not auto-patch (the safe fix changes the
function signature)."""


def record_guess(guess, history=[]):
    # GLITCH: mutable default argument — state leaks across calls.
    history.append(guess)
    return history
