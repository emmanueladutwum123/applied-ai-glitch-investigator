"""Grounded diagnosis generation — the "generation" half of RAG.

Given the retrieved glitch-pattern document and the concrete outcome of the
agent's repair loop, produce a natural-language diagnosis. Two backends:

  * ``offline`` (default) — deterministic template synthesis that pulls the
    Symptoms / Root cause / Repair-strategy sections out of the retrieved
    knowledge-base document and grounds them in the specific fix that worked.
    No network, fully reproducible — this is what the tests and the graded
    demo run against.

  * ``claude`` (optional) — if ``ANTHROPIC_API_KEY`` is set and the caller
    passes ``backend="claude"``, the same retrieved context is handed to
    Claude (model ``claude-opus-4-8``) to write the explanation. The retrieved
    document is injected as grounding context, so this stays RAG, not free
    generation. Absence of the key or the SDK never breaks the pipeline — it
    falls back to ``offline`` and says so.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

from .retriever import KBDocument

MODEL = "claude-opus-4-8"


@dataclass
class Diagnosis:
    text: str
    backend: str
    grounded_on: str  # pattern_id of the retrieved document


def _section(body: str, heading: str) -> str:
    """Pull one '## Heading' section body out of a knowledge-base doc."""
    pattern = rf"##\s*{re.escape(heading)}\s*\n(.*?)(?=\n##\s|\Z)"
    m = re.search(pattern, body, re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _offline_diagnosis(*, doc: KBDocument, fix_found: bool,
                       winning_operator: str | None,
                       fix_description: str | None) -> str:
    symptoms = _section(doc.body, "Symptoms")
    root_cause = _section(doc.body, "Typical root cause")
    strategy = _section(doc.body, "Repair strategy")

    lines = [f"Diagnosis: **{doc.title}** (pattern `{doc.pattern_id}`, "
             f"severity: {doc.severity})."]
    if symptoms:
        lines.append(f"\nWhy this pattern: {symptoms}")
    if root_cause:
        lines.append(f"\nLikely root cause: {root_cause}")

    if fix_found and fix_description:
        lines.append(
            f"\nVerified repair: applying the `{winning_operator}` operator "
            f"({fix_description}) made every oracle test pass. This is a "
            f"confirmed fix, not a guess — the test suite is the oracle.")
    else:
        lines.append(
            "\nNo mutation from this pattern's repair operators made the tests "
            "pass. The diagnosis above is the most likely cause by retrieval, "
            "but a human should confirm — the fix may be structural (a "
            "signature change) rather than a local edit.")
        if strategy:
            lines.append(f"\nSuggested manual repair strategy: {strategy}")

    return "\n".join(lines)


def _claude_diagnosis(*, doc: KBDocument, report: str, code: str,
                      fix_found: bool, winning_operator: str | None,
                      fix_description: str | None) -> str | None:
    """Optional. Returns None if the backend is unavailable so the caller can
    fall back to the offline synthesizer."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        return None

    grounding = (
        f"Retrieved knowledge-base pattern (id={doc.pattern_id}, "
        f"title={doc.title}):\n\n{doc.body}\n\n"
        f"Outcome of the automated repair loop: "
        f"{'a fix was verified' if fix_found else 'no automated fix passed'}"
    )
    if fix_found:
        grounding += (f" via operator `{winning_operator}` ({fix_description}).")

    system = (
        "You are a code-glitch investigator. Using ONLY the retrieved pattern "
        "below as grounding, explain the bug and the fix in 4-6 sentences. Do "
        "not invent pattern names not in the grounding.")
    user = (f"{grounding}\n\nBug report: {report}\n\nSuspect code:\n```python\n"
            f"{code}\n```\n\nWrite the grounded diagnosis.")

    try:
        client = anthropic.Anthropic()
        resp = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            thinking={"type": "adaptive"},
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return next((b.text for b in resp.content if b.type == "text"), None)
    except Exception:
        # Any API/SDK failure must not break the pipeline.
        return None


def generate_diagnosis(*, doc: KBDocument, report: str, code: str,
                       fix_found: bool, winning_operator: str | None,
                       fix_description: str | None,
                       backend: str = "offline") -> Diagnosis:
    if backend == "claude":
        text = _claude_diagnosis(
            doc=doc, report=report, code=code, fix_found=fix_found,
            winning_operator=winning_operator, fix_description=fix_description)
        if text is not None:
            return Diagnosis(text=text, backend="claude",
                             grounded_on=doc.pattern_id)
        # Fall through to offline if Claude was unavailable.

    text = _offline_diagnosis(
        doc=doc, fix_found=fix_found, winning_operator=winning_operator,
        fix_description=fix_description)
    return Diagnosis(text=text, backend="offline", grounded_on=doc.pattern_id)
