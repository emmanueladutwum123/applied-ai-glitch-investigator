# 🕵️ AI Game Glitch Investigator

An applied AI system that **diagnoses and repairs bugs in Python game-logic
code** — automatically. Give it a plain-English bug report, the suspect module,
and a test suite; it retrieves the matching glitch pattern from a knowledge
base, generates candidate fixes, tests each one in a sandbox, and returns a
grounded diagnosis, a *verified* patch, and a confidence score.

It combines three of the four advanced AI features from the brief:
**Retrieval-Augmented Generation (RAG)**, an **agentic workflow** (plan → act →
check → self-correct), and a **reliability/testing system** (the fixes are
validated by an oracle, not asserted on faith).

---

## Base project (Modules 1–3)

This extends my **Game Glitch Investigator: Guessing Game** — a Streamlit
number-guessing game (`app.py`, `logic_utils.py`) that I debugged by hand for
the earlier module. Its original goal was to reproduce and fix "glitches" in
game logic: the hint direction was inverted (`check_guess` said "Too High" for
low guesses), the score kept resetting, and bad input crashed the app. I fixed
those manually and verified them with a handful of `pytest` unit tests
(`tests/test_game_logic.py`).

**This project turns that human debugging process into an AI system.** Where I
previously investigated one glitch by hand, the AI Glitch Investigator now
retrieves the relevant glitch knowledge, hypothesizes a cause, and repairs the
code on its own — the same classes of bug (inverted comparisons, off-by-one
boundaries, unhandled input, score accumulators, state leaks) that the original
game suffered from.

---

## What it does

Given `(bug report, suspect module, oracle tests)` it produces:

| Output | Description |
| --- | --- |
| **Diagnosis** | A grounded natural-language explanation of the glitch, drawn from the retrieved knowledge-base pattern. |
| **Verified patch** | The repaired source — only returned if it makes **every** oracle test pass. |
| **Confidence** | A 0–1 score with a band (`high`/`medium`/`low`/`very low`) from four signals. |
| **Agent trace** | The full PERCEIVE → RETRIEVE → HYPOTHESIZE → ACT → VERIFY → REFLECT → EXPLAIN log. |

---

## Architecture overview

The system is an **agentic loop** wrapped around a **RAG retriever** and a
**test oracle**.

![System architecture](assets/architecture.png)

_Source: [`diagrams/architecture.mmd`](diagrams/architecture.mmd) (Mermaid)._

```
Bug report + code + tests
        │
        ▼
  1. PERCEIVE     guardrails validate input; run baseline tests
  2. RETRIEVE     RAG: TF-IDF rank glitch-pattern docs in the knowledge base
  3. HYPOTHESIZE  order repair operators by the retrieved pattern
  4. ACT          generate small AST-level mutation candidates
  5. VERIFY       run the oracle test suite on each candidate (sandboxed)
  6. REFLECT      pass? accept it. fail? try the next operator/pattern
  7. EXPLAIN      grounded diagnosis (RAG) + confidence score
        │
        ▼
Diagnosis · verified patch · confidence · trace   →  human review if low-confidence
```

Why this shape:

- **RAG is load-bearing, not decorative.** The retrieved pattern decides *which
  repair operators the agent tries first* and *what the diagnosis says* — it
  changes the system's behavior, it isn't printed alongside a canned answer.
- **The test oracle is the reliability backbone.** A candidate fix is only ever
  returned if it makes every test pass, so the agent can't hand back a
  plausible-but-wrong patch. This is mutation-based automated program repair:
  propose minimal edits, keep the one the tests accept.
- **Guardrails + logging** wrap every run (input size/AST/import checks, a
  bounded iteration count, a sandboxed subprocess with a timeout, and a full
  audit log at `logs/investigator.log`).

### Components

| Path | Role |
| --- | --- |
| `investigator/knowledge_base/*.md` | RAG corpus — one document per glitch pattern. |
| `investigator/retriever.py` | TF-IDF cosine retriever (pure Python, no heavy deps). |
| `investigator/mutations.py` | Repair operators (the agent's action space), AST-based. |
| `investigator/verifier.py` | Sandboxed pytest oracle. |
| `investigator/diagnoser.py` | Grounded diagnosis — offline template + optional Claude backend. |
| `investigator/confidence.py` | Confidence scoring from four signals. |
| `investigator/guardrails.py` | Input validation and safety limits. |
| `investigator/logging_setup.py` | Structured logging. |
| `investigator/agent.py` | The orchestrating agentic loop. |
| `cli.py` | Command-line entry point. |
| `evaluate.py` | Reliability/evaluation harness over the sample corpus. |
| `samples/` | Buggy modules + oracle tests + `manifest.json`. |

---

## Setup

Requires **Python 3.9+** (developed on 3.13). Only dependency is `pytest`.

```bash
git clone https://github.com/emmanueladutwum123/applied-ai-glitch-investigator.git
cd applied-ai-glitch-investigator

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # pytest
```

That's it — no API keys, no network. (An **optional** Claude-backed diagnosis
mode activates only if you set `ANTHROPIC_API_KEY` and pass `--backend claude`;
without it the system runs fully offline and deterministically.)

---

## Usage

Investigate a bundled sample:

```bash
python cli.py --sample inverted     # ids: inverted, attempts, parsing, scoring, clamping, history
```

Investigate your own files:

```bash
python cli.py \
  --report "hints are backwards — too low says Too High" \
  --module samples/inverted.py --module-name inverted \
  --tests samples/inverted_test.py
```

Machine-readable output, and the reliability harness:

```bash
python cli.py --sample parsing --json
python evaluate.py       # runs all samples, writes docs/evaluation_report.md
```

---

## Sample interactions

Full verbatim logs (regenerable) are in
[`docs/sample_runs.md`](docs/sample_runs.md). Three representative cases:

### 1. Inverted hint logic — **auto-fixed** (`python cli.py --sample inverted`)

Input bug report: *"The guessing game gives backwards hints… the direction of
the comparison feels inverted."*

```text
Diagnosed pattern : inverted_comparison
Fix found         : YES
Confidence        : 0.878 (high)
Oracle result     : 3/3 tests passed

--- Verified patch ---
def check_guess(guess, secret):
    if guess > secret:
        return 'Too High'
    elif guess < secret:
        return 'Too Low'
    return 'Correct'

--- Agent trace ---
 2. PERCEIVE: baseline oracle result -> 1/3 tests passed
 3. RETRIEVE: top patterns -> inverted_comparison(0.630), off_by_one(0.063), ...
 5. ACT: operator 'swap_comparisons' produced 3 candidate patch(es)
 6. VERIFY: candidate #3 PASSED (flip comparison direction (all comparisons)) -> 3/3 tests passed
 8. EXPLAIN: confidence 0.878 (high)
```

### 2. Crash on bad input — **auto-fixed** (`python cli.py --sample parsing`)

Input: *"The app crashes with a ValueError the moment the player types letters…
no input validation around the int() cast."* The agent applies the
`guard_int_cast` operator, wrapping the body in `try/except (ValueError,
TypeError): return -1`, and verifies 3/3 tests pass.

### 3. State leak (mutable default) — **diagnosed, NOT auto-patched** (`python cli.py --sample history`)

Input: *"A brand-new game still remembers guesses from the previous game… state
leaks between calls."*

```text
Diagnosed pattern : mutable_default_argument
Fix found         : NO
Confidence        : 0.32 (low)
```

The agent correctly identifies the mutable-default-argument pattern but
**deliberately declines to auto-patch it** (the safe fix changes the function
signature), reports low confidence, and flags it for a human. This honest
"I diagnosed it but can't safely fix it" behavior is by design — see the model
card.

---

## Testing & reliability

Two layers:

1. **Unit tests** (`tests/`) — 29 tests covering the retriever, mutation
   operators, sandboxed verifier, confidence scoring, and end-to-end agent
   behavior (including guardrail rejections and the no-bug path).

   ```bash
   python -m pytest tests/ -q      # 29 passed
   ```

2. **Evaluation harness** (`evaluate.py`) — runs the agent against the whole
   sample corpus and measures retrieval accuracy, repair correctness, and mean
   confidence. Latest run ([`docs/evaluation_report.md`](docs/evaluation_report.md)):

   | Metric | Result |
   | --- | --- |
   | Retrieval accuracy (top pattern == expected) | **6/6** |
   | Repair behavior correct (fixed when it should, left alone when it shouldn't) | **6/6** |
   | Auto-fixes produced (of cases where a local fix was expected) | **4/4** |
   | Mean confidence on fixable cases | **0.854** |

**What worked, what didn't, what I learned:** all four local-glitch classes
(inverted comparison, off-by-one, unhandled input, accumulator overwrite) are
diagnosed *and* auto-repaired with high confidence. The mutable-default-argument
case is diagnosed correctly but not auto-fixed — the safe repair is structural
(a signature change) rather than a local edit, so the agent reports it and
steps back rather than guessing. The healthy module is correctly left untouched.
The big lesson: pairing retrieval (for *what* is wrong) with a test oracle (for
*whether the fix is right*) is what makes the output trustworthy — retrieval
alone would produce confident-sounding but unverified answers.

---

## Design decisions & trade-offs

- **Deterministic, offline core over an LLM-in-the-loop.** The repair engine and
  retriever are fully deterministic so the system is reproducible and gradeable
  without an API key. The Claude backend is an *optional* enhancement for richer
  prose, gated so its absence never breaks a run. Trade-off: the offline
  diagnosis is template-grounded rather than free-form.
- **Mutation-based repair over free-form code generation.** Small AST mutations
  validated by a test oracle guarantee any returned patch actually passes the
  tests. Trade-off: the action space is bounded to the operator set, so it fixes
  the common local glitch families rather than arbitrary bugs — a deliberate
  precision-over-coverage choice.
- **From-scratch TF-IDF over a vector-DB / embeddings stack.** Keeps the
  dependency footprint to just `pytest` and the whole pipeline reproducible.
  Trade-off: keyword-level retrieval rather than semantic embeddings (mitigated
  by curated keyword lists in each knowledge-base doc).
- **Refuse to auto-patch structural bugs.** Better to diagnose honestly and hand
  off than to apply an unsafe signature-changing rewrite.

---

## Reflection & ethics

The graded responsible-AI reflection — how I collaborated with AI, one helpful
and one flawed AI suggestion, and the system's limitations and biases — is in
[`model_card.md`](model_card.md).

---

## Project layout

```
applied-ai-glitch-investigator/
├── investigator/            # the AI system (package)
│   ├── knowledge_base/      # RAG corpus (glitch-pattern docs)
│   ├── retriever.py  mutations.py  verifier.py  diagnoser.py
│   ├── confidence.py  guardrails.py  logging_setup.py  agent.py
├── samples/                 # buggy modules + oracle tests + manifest.json
├── tests/                   # 29 unit + integration tests
├── diagrams/architecture.mmd   # system architecture (Mermaid source)
├── assets/                  # supplementary images
├── docs/                    # evaluation_report.md, sample_runs.md
├── cli.py  evaluate.py
├── model_card.md  requirements.txt
└── app.py  logic_utils.py   # original Module 1–3 base project
```
