# Reproducible Interaction Logs

_These are verbatim outputs of `python cli.py`. Regenerate with the commands shown. The agent is deterministic, so re-running produces the same diagnoses, patches, and confidence scores._

---

## Example 1 — Inverted comparison (auto-fixed)

```console
$ python cli.py --sample inverted

======================================================================
  AI GLITCH INVESTIGATOR — REPORT
======================================================================

Diagnosed pattern : inverted_comparison
Fix found         : YES
Confidence        : 0.878 (high)
Candidates tried  : 3
Oracle result     : 3/3 tests passed
Diagnosis backend : offline
Elapsed           : 0.663s

--- Diagnosis --------------------------------------------------------
Diagnosis: **Inverted comparison / swapped hint logic** (pattern `inverted_comparison`, severity: high).

Why this pattern: The program compiles and runs, but the *direction* of its feedback is
backwards. A guessing game tells the player "Too High" when their guess is
actually too low, or a threshold check triggers on the wrong side. Nothing
crashes — the values are simply mapped to the opposite outcome.

Likely root cause: Either the comparison operators are flipped (`<` written where `>` was
intended) or the two branch results (e.g. the strings `"Too High"` and
`"Too Low"`) are swapped. This is the classic "Game Glitch Investigator"
bug: `check_guess` returned "Too Low" for guesses above the secret number.

Verified repair: applying the `swap_comparisons` operator (flip comparison direction (all comparisons)) made every oracle test pass. This is a confirmed fix, not a guess — the test suite is the oracle.

--- Verified patch ---------------------------------------------------
(operator: swap_comparisons — flip comparison direction (all comparisons))

"""Guessing-game hint logic. Contains a glitch."""

def check_guess(guess, secret):
    if guess > secret:
        return 'Too High'
    elif guess < secret:
        return 'Too Low'
    return 'Correct'

--- Agent trace ------------------------------------------------------
 1. PERCEIVE: inputs validated (module=inverted, report_len=203, source_len=252)
 2. PERCEIVE: baseline oracle result -> 1/3 tests passed
 3. RETRIEVE: top patterns -> inverted_comparison(0.630), off_by_one(0.063), mutable_default_argument(0.029)
 4. HYPOTHESIZE: operator plan -> swap_comparisons, swap_string_literals, off_by_one, flip_boundaries, augment_assignment, guard_int_cast
 5. ACT: operator 'swap_comparisons' produced 3 candidate patch(es)
 6. VERIFY: candidate #3 PASSED (flip comparison direction (all comparisons)) -> 3/3 tests passed
 7. EXPLAIN: diagnosis generated via 'offline' backend, grounded on 'inverted_comparison'
 8. EXPLAIN: confidence 0.878 (high)
======================================================================

```

## Example 2 — Unhandled input / crash on bad input (auto-fixed)

```console
$ python cli.py --sample parsing

======================================================================
  AI GLITCH INVESTIGATOR — REPORT
======================================================================

Diagnosed pattern : unhandled_input
Fix found         : YES
Confidence        : 0.86 (high)
Candidates tried  : 1
Oracle result     : 3/3 tests passed
Diagnosis backend : offline
Elapsed           : 0.373s

--- Diagnosis --------------------------------------------------------
Diagnosis: **Unhandled / unvalidated input** (pattern `unhandled_input`, severity: high).

Why this pattern: The program crashes with a `ValueError` or `TypeError` the moment a user
types something unexpected — letters, an empty box, symbols. Instead of a
friendly "please enter a number" message the whole app dies with a
traceback.

Likely root cause: A raw `int(user_input)` (or similar cast) with no `try/except` around it.
Any non-numeric input raises and is never caught. The original project
fixed this by adding `parse_guess`, which returns a sentinel (`-1`) on bad
input instead of raising.

Verified repair: applying the `guard_int_cast` operator (guard int() cast in parse_guess() with try/except -> -1) made every oracle test pass. This is a confirmed fix, not a guess — the test suite is the oracle.

--- Verified patch ---------------------------------------------------
(operator: guard_int_cast — guard int() cast in parse_guess() with try/except -> -1)

"""Input parsing for the guessing game. Contains a glitch."""

def parse_guess(raw):
    try:
        return int(raw)
    except (ValueError, TypeError):
        return -1

--- Agent trace ------------------------------------------------------
 1. PERCEIVE: inputs validated (module=parsing, report_len=166, source_len=166)
 2. PERCEIVE: baseline oracle result -> 1/3 tests passed
 3. RETRIEVE: top patterns -> unhandled_input(0.544), inverted_comparison(0.059), mutable_default_argument(0.032)
 4. HYPOTHESIZE: operator plan -> guard_int_cast, swap_comparisons, swap_string_literals, off_by_one, flip_boundaries, augment_assignment
 5. ACT: operator 'guard_int_cast' produced 1 candidate patch(es)
 6. VERIFY: candidate #1 PASSED (guard int() cast in parse_guess() with try/except -> -1) -> 3/3 tests passed
 7. EXPLAIN: diagnosis generated via 'offline' backend, grounded on 'unhandled_input'
 8. EXPLAIN: confidence 0.86 (high)
======================================================================

```

## Example 3 — Structural bug diagnosed but NOT auto-patched (flagged for a human)

```console
$ python cli.py --sample history

======================================================================
  AI GLITCH INVESTIGATOR — REPORT
======================================================================

Diagnosed pattern : mutable_default_argument
Fix found         : NO
Confidence        : 0.32 (low)
Candidates tried  : 0
Oracle result     : 0/1 tests passed
Diagnosis backend : offline
Elapsed           : 0.139s

--- Diagnosis --------------------------------------------------------
Diagnosis: **Mutable default argument (state leaks between calls)** (pattern `mutable_default_argument`, severity: medium).

Why this pattern: State bleeds across independent calls. A function that should start with an
empty history returns items from a *previous* call; a fresh game remembers
old guesses.

Likely root cause: A mutable default argument — `def record(guess, history=[])`. Python
evaluates the default once at definition time, so every call without an
explicit argument shares the same list.

No mutation from this pattern's repair operators made the tests pass. The diagnosis above is the most likely cause by retrieval, but a human should confirm — the fix may be structural (a signature change) rather than a local edit.

Suggested manual repair strategy: 1. Change the default to `None` and create a fresh container inside the body:
   `history = history or []`.
2. This is a structural fix; the investigator flags it and explains it rather
   than auto-mutating, because the safe rewrite changes the signature.

--- Agent trace ------------------------------------------------------
 1. PERCEIVE: inputs validated (module=history, report_len=171, source_len=328)
 2. PERCEIVE: baseline oracle result -> 0/1 tests passed
 3. RETRIEVE: top patterns -> mutable_default_argument(0.568), inverted_comparison(0.052), off_by_one(0.026)
 4. HYPOTHESIZE: operator plan -> swap_comparisons, swap_string_literals, off_by_one, flip_boundaries, augment_assignment, guard_int_cast
 5. EXPLAIN: diagnosis generated via 'offline' backend, grounded on 'mutable_default_argument'
 6. EXPLAIN: confidence 0.32 (low)
======================================================================

```

## Example 4 — Machine-readable JSON output

```console
$ python cli.py --sample scoring --json
{
  "diagnosed_pattern": "accumulator_overwrite",
  "diagnosis": "Diagnosis: **Accumulator overwrite (score/count not accumulating)** (pattern `accumulator_overwrite`, severity: medium).\n\nWhy this pattern: A running total refuses to grow. The score is always 1, the attempt counter\nnever climbs past its starting value, or a tally resets every round even\nthough items keep arriving.\n\nLikely root cause: A plain assignment (`score = 1` or `total = points`) sits where an augmented\nassignment (`score += 1`, `total += points`) was intended, so each update\noverwrites the accumulator instead of adding to it. In the guessing game the\nscore \"reset to 1 or disappeared\" because of exactly this.\n\nVerified repair: applying the `augment_assignment` operator (convert assignment #2 to '+=') made every oracle test pass. This is a confirmed fix, not a guess \u2014 the test suite is the oracle.",
  "diagnosis_backend": "offline",
  "fix_found": true,
  "fixed_source": "\"\"\"Round-score tally for the guessing game. Contains a glitch.\"\"\"\n\ndef tally_points(rounds):\n    total = 0\n    for points in rounds:\n        total += points\n    return total",
  "winning_operator": "augment_assignment",
  "fix_description": "convert assignment #2 to '+='",
  "confidence": 0.878,
  "confidence_band": "high",
  "confidence_signals": {
    "retrieval_score": 0.62,
    "fix_found": true,
    "operator_aligned": true,
    "candidates_tried": 2,
    "efficiency": 0.95
  },
  "retrieved": [
    {
      "pattern_id": "accumulator_overwrite",
      "score": 0.6198
    },
    {
      "pattern_id": "off_by_one",
      "score": 0.0403
    },
    {
      "pattern_id": "mutable_default_argument",
      "score": 0.0263
    }
  ],
  "candidates_tried": 2,
  "verification_summary": "3/3 tests passed",
  "elapsed_seconds": 0.366,
  "steps": [
    "PERCEIVE: inputs validated (module=scoring, report_len=165, source_len=249)",
    "PERCEIVE: baseline oracle result -> 2/3 tests passed",
    "RETRIEVE: top patterns -> accumulator_overwrite(0.620), off_by_one(0.040), mutable_default_argument(0.026)",
    "HYPOTHESIZE: operator plan -> augment_assignment, off_by_one, flip_boundaries, swap_comparisons, swap_string_literals, guard_int_cast",
    "ACT: operator 'augment_assignment' produced 2 candidate patch(es)",
    "VERIFY: candidate #2 PASSED (convert assignment #2 to '+=') -> 3/3 tests passed",
    "EXPLAIN: diagnosis generated via 'offline' backend, grounded on 'accumulator_overwrite'",
    "EXPLAIN: confidence 0.878 (high)"
  ]
}
```
