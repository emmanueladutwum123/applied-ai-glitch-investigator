# Model Card — AI Game Glitch Investigator

## Overview

| | |
| --- | --- |
| **System** | AI Game Glitch Investigator |
| **Type** | Agentic RAG system for automated diagnosis + repair of Python game-logic bugs |
| **Base project** | Game Glitch Investigator: Guessing Game (Modules 1–3) |
| **AI features** | Retrieval-Augmented Generation · Agentic workflow · Reliability/testing system |
| **Inputs** | A natural-language bug report, a suspect `.py` module, a `pytest` oracle suite |
| **Outputs** | Grounded diagnosis, verified patch (if any), confidence score, agent trace |
| **Intended use** | Educational / assistive triage of *small, single-module* game-logic glitches |
| **Not for** | Production auto-merge, security-sensitive code, or arbitrary large codebases |

---

## How the system works (one paragraph)

A bounded agent loop retrieves the most relevant glitch pattern from a Markdown
knowledge base (TF-IDF cosine), uses that pattern to prioritize a set of small
AST-level "repair operators," applies each candidate patch, and runs the user's
own test suite as an oracle — keeping the first patch that makes every test
pass. It then writes a diagnosis grounded in the retrieved document and scores
its own confidence. If no candidate passes, it still reports the diagnosis but
flags the case for a human.

---

## Responsible-AI reflection

### How I collaborated with AI

I built this system *with* an AI coding assistant (Claude) as a pair-programmer.
I set the architecture and the guarantees I wanted (RAG must drive behavior; no
patch should be returned unless the tests actually pass; the system must run
offline for reproducibility), and used the assistant to draft the AST mutation
operators, the TF-IDF retriever, and the test harness. I treated its output the
same way this system treats its own: **nothing was trusted until it passed
tests.** Every component has unit tests, and the end-to-end behavior is checked
by the evaluation harness. Several of the assistant's first drafts were wrong
and only surfaced *because* the tests failed — which is exactly the philosophy
the project is built around.

### One helpful AI suggestion

The single most valuable AI suggestion was to make the **test suite the oracle
for the repair loop** rather than trying to have the model reason its way to a
"correct" fix. This reframed the whole project from "generate a fix and hope"
to *mutation-based program repair*: propose minimal edits, and let the tests
decide. It's what lets the system honestly say "this is a verified fix, not a
guess," and it's the reason a wrong-but-plausible patch can never be returned.

### One flawed AI suggestion

An early AI-drafted version of the pytest-output parser (`verifier.py`) only
recognized the `====== 1 passed ======` summary line **with** its `=`
decoration. Under `pytest -q` that decoration is dropped (`1 passed in 0.00s`),
so the parser silently reported `0/0 tests passed` for *every* candidate — which
made the agent think no fix ever worked. It looked plausible and even had a
passing-looking structure, but it was wrong in a way that would have quietly
disabled the entire repair loop. I caught it because the integration tests
failed, then rewrote the parser to match the counts with a regex regardless of
decoration. Lesson reinforced: AI-generated code that *looks* right still has to
be verified against real output, especially at brittle text-parsing boundaries.

### Biases and fairness considerations

- **Pattern coverage bias.** The system can only diagnose glitches that exist in
  its knowledge base and only auto-fix those with a matching repair operator. A
  bug outside those families will be mapped to the *nearest* known pattern —
  confidently phrased but potentially misleading. This is mitigated by the test
  oracle (a wrong pattern almost never yields a passing patch) and by capping
  confidence low whenever no fix is verified.
- **Keyword-retrieval bias.** Retrieval is lexical, so a bug report that uses
  different vocabulary than the knowledge-base keywords may mis-rank. I mitigated
  this with curated keyword lists per pattern, but semantic embeddings would
  generalize better.
- **English-only.** Reports and knowledge base are English; other languages are
  not supported.

### Limitations

- Targets **small, single-module** game logic — not multi-file projects or
  large systems.
- The repair action space is a fixed set of AST mutations; structural bugs (e.g.
  a mutable default argument that needs a signature change) are diagnosed but
  intentionally **not** auto-patched.
- Requires the user to supply an oracle test suite; the quality of the fix is
  only as good as those tests. A weak test suite could let an incomplete patch
  pass.
- The optional Claude diagnosis backend, when enabled, can produce phrasing not
  strictly grounded in the retrieved doc; the default offline backend is fully
  deterministic and grounded.

---

## Testing results

Two layers of testing (reproduce with `python -m pytest tests/ -q` and
`python evaluate.py`).

### Automated unit + integration tests — **29/29 passed**

Cover the retriever, every mutation operator, the sandboxed verifier, confidence
scoring, guardrail rejections (unparseable source, blocked imports), the no-bug
path, and end-to-end repair on every fixable sample.

### Evaluation harness (human-defined criteria, machine-checked)

Full report: [`docs/evaluation_report.md`](docs/evaluation_report.md).

| Sample | Expected pattern | Diagnosed correctly | Expected fix | Fix produced | Behavior correct | Confidence |
| --- | --- | :---: | :---: | :---: | :---: | :---: |
| inverted | inverted_comparison | ✅ | yes | yes | ✅ | 0.878 |
| attempts | off_by_one | ✅ | yes | yes | ✅ | high |
| parsing | unhandled_input | ✅ | yes | yes | ✅ | high |
| scoring | accumulator_overwrite | ✅ | yes | yes | ✅ | high |
| clamping | none (healthy) | ✅ | no | no | ✅ | n/a |
| history | mutable_default_argument | ✅ | no (structural) | no | ✅ | 0.32 |

**Summary:** retrieval accuracy **6/6**; repair behavior correct **6/6**;
auto-fixes produced **4/4** of the cases where a local fix was expected; mean
confidence on fixable cases **0.854**. The two non-fixed cases are *correct*
outcomes: the healthy module is left untouched, and the structural bug is
diagnosed but flagged for human review with low confidence rather than
force-patched.

### What I learned

The reliability of an AI system is mostly about **what it refuses to claim.**
The parts of this project that make it trustworthy are the negative behaviors —
returning no patch when nothing passes the tests, capping confidence low on
unverified diagnoses, and declining to auto-fix structural bugs. Retrieval and
generation get the attention, but the test oracle and the guardrails are what
turn a plausible-sounding assistant into a dependable one.
