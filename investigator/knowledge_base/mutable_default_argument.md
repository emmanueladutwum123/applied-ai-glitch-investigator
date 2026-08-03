---
pattern_id: mutable_default_argument
title: Mutable default argument (state leaks between calls)
severity: medium
repair_operators: []
keywords: mutable default, shared state, list default, dict default, leaks, persists, previous call, history, remembers, def foo(x=[])
---

# Mutable default argument (state leaks between calls)

## Symptoms
State bleeds across independent calls. A function that should start with an
empty history returns items from a *previous* call; a fresh game remembers
old guesses.

## Typical root cause
A mutable default argument — `def record(guess, history=[])`. Python
evaluates the default once at definition time, so every call without an
explicit argument shares the same list.

## How to confirm
Call the function twice without passing the collection. If the second call
sees data from the first, the default is shared.

## Repair strategy
1. Change the default to `None` and create a fresh container inside the body:
   `history = history or []`.
2. This is a structural fix; the investigator flags it and explains it rather
   than auto-mutating, because the safe rewrite changes the signature.
