---
pattern_id: inverted_comparison
title: Inverted comparison / swapped hint logic
severity: high
repair_operators: [swap_comparisons, swap_string_literals]
keywords: too high, too low, hint, backwards, inverted, swapped, reversed, opposite, wrong direction, guess, comparison, greater, less than
---

# Inverted comparison / swapped hint logic

## Symptoms
The program compiles and runs, but the *direction* of its feedback is
backwards. A guessing game tells the player "Too High" when their guess is
actually too low, or a threshold check triggers on the wrong side. Nothing
crashes — the values are simply mapped to the opposite outcome.

## Typical root cause
Either the comparison operators are flipped (`<` written where `>` was
intended) or the two branch results (e.g. the strings `"Too High"` and
`"Too Low"`) are swapped. This is the classic "Game Glitch Investigator"
bug: `check_guess` returned "Too Low" for guesses above the secret number.

## How to confirm
Feed a value you *know* is below the target and check whether the reported
direction matches. If a known-low input reports "high" (or vice versa), the
comparison is inverted.

## Repair strategy
1. Swap the comparison operators back (`<` <-> `>`, `<=` <-> `>=`).
2. If the operators are correct, swap the two result branches instead.
3. Re-run the oracle tests after each single change; keep the first
   mutation that makes every test pass.
