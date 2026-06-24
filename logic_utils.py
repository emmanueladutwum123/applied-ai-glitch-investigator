"""
logic_utils.py - Core game logic helper functions for the Guessing Game.
"""

def check_guess(guess: int, secret_number: int) -> str:
    """
    Compares the user's guess against the secret number and returns the correct hint.
    FIX: Corrected inverted high/low logic.
    """
    if guess < secret_number:
        return "Too Low"
    elif guess > secret_number:
        return "Too High"
    else:
        return "Correct"

def parse_guess(guess_input: str) -> int:
    """
    Safely parses string input into an integer. Returns -1 if invalid.
    """
    try:
        return int(guess_input)
    except (ValueError, TypeError):
        return -1
