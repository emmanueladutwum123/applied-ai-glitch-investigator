---
pattern_id: accumulator_overwrite
title: Accumulator overwrite (score/count not accumulating)
severity: medium
repair_operators: [augment_assignment]
keywords: score, count, counter, attempts, tally, total, reset, overwrite, not adding, stuck, always one, increment, accumulate
---

# Accumulator overwrite (score/count not accumulating)

## Symptoms
A running total refuses to grow. The score is always 1, the attempt counter
never climbs past its starting value, or a tally resets every round even
though items keep arriving.

## Typical root cause
A plain assignment (`score = 1` or `total = points`) sits where an augmented
assignment (`score += 1`, `total += points`) was intended, so each update
overwrites the accumulator instead of adding to it. In the guessing game the
score "reset to 1 or disappeared" because of exactly this.

## How to confirm
Call the update path two or more times and check the total. If it never
exceeds the value of a single step, the accumulator is being overwritten.

## Repair strategy
1. Convert `target = expr` to `target += expr` where `target` is the running
   total.
2. Re-run oracle tests that update the total multiple times.
3. Keep the change only if the cumulative total is now correct.
