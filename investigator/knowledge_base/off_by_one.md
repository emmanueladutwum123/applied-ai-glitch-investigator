---
pattern_id: off_by_one
title: Off-by-one / boundary error
severity: medium
repair_operators: [off_by_one, flip_boundaries]
keywords: off by one, boundary, edge, range, inclusive, exclusive, last, first, missing, extra, fencepost, limit, max attempts, out of bounds, index
---

# Off-by-one / boundary error

## Symptoms
The logic is *almost* right but fails at the edges: the final attempt is
never counted, the maximum value can never be guessed, a loop runs one time
too many or too few, or `range()` stops one short of where it should.

## Typical root cause
A `<` used where `<=` was intended (or vice versa), a `range(n)` that should
be `range(n + 1)`, or an integer literal that is one away from the correct
bound. In the guessing game this showed up as "you win on attempt 5" never
triggering because the check used `attempts > MAX` instead of `>=`.

## How to confirm
Test exactly at the boundary value (the largest legal guess, the last
allowed attempt, index 0 and index len-1). Off-by-one bugs pass in the
middle of the range and fail only at the edges.

## Repair strategy
1. Try flipping strict/non-strict boundaries (`<` <-> `<=`, `>` <-> `>=`).
2. Try adjusting integer constants by +/- 1, one at a time.
3. Verify each candidate against boundary-focused oracle tests.
