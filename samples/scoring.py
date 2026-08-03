"""Round-score tally for the guessing game. Contains a glitch."""


def tally_points(rounds):
    total = 0
    for points in rounds:
        # GLITCH: overwrites the running total instead of accumulating it.
        total = points
    return total
