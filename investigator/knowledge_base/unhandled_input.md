---
pattern_id: unhandled_input
title: Unhandled / unvalidated input
severity: high
repair_operators: [guard_int_cast]
keywords: crash, valueerror, typeerror, invalid input, int, parse, cast, exception, empty, non-numeric, letters, validation, guardrail, traceback
---

# Unhandled / unvalidated input

## Symptoms
The program crashes with a `ValueError` or `TypeError` the moment a user
types something unexpected — letters, an empty box, symbols. Instead of a
friendly "please enter a number" message the whole app dies with a
traceback.

## Typical root cause
A raw `int(user_input)` (or similar cast) with no `try/except` around it.
Any non-numeric input raises and is never caught. The original project
fixed this by adding `parse_guess`, which returns a sentinel (`-1`) on bad
input instead of raising.

## How to confirm
Pass an empty string and a non-numeric string. Correct code returns a
sentinel or validation message; broken code raises an exception.

## Repair strategy
1. Wrap the cast in `try/except (ValueError, TypeError)` and return a
   sentinel value on failure.
2. Keep the happy path unchanged so valid numbers still parse.
3. Confirm with oracle tests that pass both valid and invalid inputs.
