"""The agentic investigator loop.

This is the top-level orchestrator that turns the pieces into an autonomous
agent. Given a natural-language bug report, the suspect source, and an oracle
test suite, it runs a perceive -> retrieve -> hypothesize -> act -> verify ->
reflect loop:

  1. PERCEIVE   validate inputs through the guardrails.
  2. RETRIEVE   RAG: rank glitch-pattern documents against report + code.
  3. HYPOTHESIZE order candidate repair operators by the retrieved patterns.
  4. ACT        generate mutation candidates for the top operator.
  5. VERIFY     run the oracle tests on each candidate (the test oracle).
  6. REFLECT    accept the first candidate that passes; otherwise fall back to
                the next operator/pattern and try again, up to a bounded number
                of iterations.
  7. EXPLAIN    generate a grounded diagnosis and a confidence score.

Every step is logged. The loop is what makes this "agentic": it plans, acts,
checks its own work against the test oracle, and self-corrects.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict

from . import mutations
from .confidence import Confidence, score_confidence
from .diagnoser import Diagnosis, generate_diagnosis
from .guardrails import (MAX_ITERATIONS, GuardrailError, validate_report,
                         validate_source)
from .logging_setup import get_logger
from .mutations import Candidate
from .retriever import KnowledgeRetriever, RetrievalResult
from .verifier import VerificationResult, run_tests

log = get_logger("investigator.agent")

# Operators the mutation engine can only *suggest* (structural fixes it will
# not auto-apply). If retrieval points here and nothing else works, we still
# report the diagnosis but flag it for a human.
_ADVISORY_ONLY = {"", None}


@dataclass
class InvestigationResult:
    diagnosed_pattern: str
    diagnosis: str
    diagnosis_backend: str
    fix_found: bool
    fixed_source: str | None
    winning_operator: str | None
    fix_description: str | None
    confidence: float
    confidence_band: str
    confidence_signals: dict
    retrieved: list[dict]
    candidates_tried: int
    verification_summary: str
    elapsed_seconds: float
    steps: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


class GlitchInvestigator:
    """Autonomous agent that diagnoses and repairs game-logic glitches."""

    def __init__(self, retriever: KnowledgeRetriever | None = None,
                 diagnosis_backend: str = "offline"):
        self.retriever = retriever or KnowledgeRetriever()
        self.diagnosis_backend = diagnosis_backend

    def investigate(self, *, report: str, source: str, module_name: str,
                    test_source: str) -> InvestigationResult:
        start = time.time()
        steps: list[str] = []

        def step(msg: str) -> None:
            steps.append(msg)
            log.info(msg)

        # 1. PERCEIVE — guardrails.
        src_check = validate_source(source)
        rep_check = validate_report(report)
        if not src_check.ok:
            raise GuardrailError(f"source rejected: {src_check.reason}")
        if not rep_check.ok:
            raise GuardrailError(f"report rejected: {rep_check.reason}")
        step(f"PERCEIVE: inputs validated (module={module_name}, "
             f"report_len={len(report)}, source_len={len(source)})")

        # Establish the baseline: do the tests already pass?
        baseline = run_tests(source, module_name, test_source)
        step(f"PERCEIVE: baseline oracle result -> {baseline.summary}")
        if baseline.passed:
            return self._no_bug_result(report, source, baseline, steps, start)

        # 2. RETRIEVE — RAG over the knowledge base.
        query = f"{report}\n{source}"
        retrieved: list[RetrievalResult] = self.retriever.retrieve(query,
                                                                   top_k=3)
        top = retrieved[0]
        step("RETRIEVE: top patterns -> " + ", ".join(
            f"{r.document.pattern_id}({r.score:.3f})" for r in retrieved))

        # 3. HYPOTHESIZE — rank operators by the retrieved patterns, then fall
        #    back to the remaining registered operators.
        operator_plan = self._plan_operators(retrieved)
        step("HYPOTHESIZE: operator plan -> " + ", ".join(operator_plan))

        # 4-6. ACT / VERIFY / REFLECT — bounded generate-and-test loop.
        fix: tuple[Candidate, VerificationResult] | None = None
        candidates_tried = 0
        last_verify = baseline

        for operator in operator_plan:
            if candidates_tried >= MAX_ITERATIONS:
                step(f"REFLECT: hit iteration ceiling ({MAX_ITERATIONS})")
                break
            candidates = mutations.generate_candidates(source, operator)
            if not candidates:
                continue
            step(f"ACT: operator '{operator}' produced {len(candidates)} "
                 f"candidate patch(es)")
            for cand in candidates:
                if candidates_tried >= MAX_ITERATIONS:
                    break
                candidates_tried += 1
                result = run_tests(cand.source, module_name, test_source)
                last_verify = result
                if result.passed:
                    step(f"VERIFY: candidate #{candidates_tried} PASSED "
                         f"({cand.description}) -> {result.summary}")
                    fix = (cand, result)
                    break
                log.debug("candidate #%d failed: %s -> %s",
                          candidates_tried, cand.description, result.summary)
            if fix:
                break
            step(f"REFLECT: operator '{operator}' exhausted; moving on")

        # 7. EXPLAIN — grounded diagnosis + confidence.
        fix_found = fix is not None
        winning_operator = fix[0].operator if fix_found else None
        fix_description = fix[0].description if fix_found else None
        fixed_source = fix[0].source if fix_found else None

        operator_aligned = bool(
            fix_found and winning_operator in top.document.repair_operators)

        diagnosis: Diagnosis = generate_diagnosis(
            doc=top.document, report=report, code=source,
            fix_found=fix_found, winning_operator=winning_operator,
            fix_description=fix_description, backend=self.diagnosis_backend)
        step(f"EXPLAIN: diagnosis generated via '{diagnosis.backend}' backend, "
             f"grounded on '{diagnosis.grounded_on}'")

        confidence: Confidence = score_confidence(
            retrieval_score=top.score, fix_found=fix_found,
            operator_aligned=operator_aligned,
            candidates_tried=candidates_tried)
        step(f"EXPLAIN: confidence {confidence.score} ({confidence.band})")

        elapsed = round(time.time() - start, 3)
        return InvestigationResult(
            diagnosed_pattern=top.document.pattern_id,
            diagnosis=diagnosis.text,
            diagnosis_backend=diagnosis.backend,
            fix_found=fix_found,
            fixed_source=fixed_source,
            winning_operator=winning_operator,
            fix_description=fix_description,
            confidence=confidence.score,
            confidence_band=confidence.band,
            confidence_signals=confidence.signals,
            retrieved=[{"pattern_id": r.document.pattern_id,
                        "score": round(r.score, 4)} for r in retrieved],
            candidates_tried=candidates_tried,
            verification_summary=(fix[1].summary if fix_found
                                  else last_verify.summary),
            elapsed_seconds=elapsed,
            steps=steps,
        )

    # -- helpers --------------------------------------------------------
    def _plan_operators(self, retrieved: list[RetrievalResult]) -> list[str]:
        """Ordered, de-duplicated operator plan: retrieved patterns' operators
        first (best match leads), then any remaining registered operators as a
        safety net."""
        plan: list[str] = []
        for r in retrieved:
            for op in r.document.repair_operators:
                if op and op in mutations.OPERATORS and op not in plan:
                    plan.append(op)
        for op in mutations.OPERATORS:
            if op not in plan:
                plan.append(op)
        return plan

    def _no_bug_result(self, report, source, baseline, steps, start):
        steps.append("PERCEIVE: tests already pass — nothing to repair")
        log.info("no bug: baseline tests already pass")
        elapsed = round(time.time() - start, 3)
        return InvestigationResult(
            diagnosed_pattern="none",
            diagnosis="The provided oracle tests already pass against the "
                      "supplied source. No glitch detected.",
            diagnosis_backend="offline",
            fix_found=False, fixed_source=None, winning_operator=None,
            fix_description=None, confidence=0.0, confidence_band="n/a",
            confidence_signals={}, retrieved=[], candidates_tried=0,
            verification_summary=baseline.summary, elapsed_seconds=elapsed,
            steps=steps)
