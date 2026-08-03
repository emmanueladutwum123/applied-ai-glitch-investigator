"""Confidence scoring.

The rubric asks the AI to say *how sure it is*. We combine four signals into
a single 0-1 score with a human-readable band:

  * retrieval   — cosine similarity of the top knowledge-base match
  * fix         — did a candidate patch make every oracle test pass?
  * alignment   — did the winning operator match the retrieved pattern's
                  recommended repair? (retrieval and repair agreeing is a
                  strong signal the diagnosis is right, not lucky)
  * efficiency  — fewer candidates tried => a more targeted, trustworthy fix
"""
from __future__ import annotations

from dataclasses import dataclass

from .guardrails import MAX_ITERATIONS


@dataclass
class Confidence:
    score: float
    band: str
    signals: dict


def _band(score: float) -> str:
    if score >= 0.80:
        return "high"
    if score >= 0.55:
        return "medium"
    if score >= 0.30:
        return "low"
    return "very low"


def score_confidence(*, retrieval_score: float, fix_found: bool,
                     operator_aligned: bool,
                     candidates_tried: int) -> Confidence:
    retrieval = max(0.0, min(1.0, retrieval_score))
    efficiency = max(0.0, 1.0 - candidates_tried / MAX_ITERATIONS)

    if fix_found:
        score = (0.35 * 1.0
                 + 0.30 * retrieval
                 + 0.20 * (1.0 if operator_aligned else 0.5)
                 + 0.15 * efficiency)
    else:
        # No verified fix — cap confidence low; retrieval is the only signal.
        score = 0.15 + 0.30 * retrieval

    score = round(max(0.0, min(1.0, score)), 3)
    signals = {
        "retrieval_score": round(retrieval, 3),
        "fix_found": fix_found,
        "operator_aligned": operator_aligned,
        "candidates_tried": candidates_tried,
        "efficiency": round(efficiency, 3),
    }
    return Confidence(score=score, band=_band(score), signals=signals)
