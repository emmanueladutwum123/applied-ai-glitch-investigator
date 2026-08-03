"""The test oracle.

Given a candidate module source and a pytest test file, run the tests in an
isolated subprocess and report pass/fail. Running in a separate process with
a timeout is a guardrail: a candidate patch can loop or raise without taking
the investigator down with it.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .guardrails import VERIFY_TIMEOUT_SECONDS, is_parseable


@dataclass
class VerificationResult:
    passed: bool
    total: int
    failures: int
    detail: str

    @property
    def summary(self) -> str:
        return f"{self.total - self.failures}/{self.total} tests passed"


def run_tests(module_source: str, module_name: str,
              test_source: str) -> VerificationResult:
    """Write ``module_source`` and ``test_source`` to a temp dir and run
    pytest against them.

    The test file is expected to import the module under ``module_name``.
    """
    if not is_parseable(module_source):
        return VerificationResult(False, 0, 0, "candidate does not parse")

    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        (tmpdir / f"{module_name}.py").write_text(module_source,
                                                  encoding="utf-8")
        (tmpdir / "test_candidate.py").write_text(test_source,
                                                  encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--no-header",
                 "test_candidate.py"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=VERIFY_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return VerificationResult(
                False, 0, 0,
                f"verification timed out after {VERIFY_TIMEOUT_SECONDS}s")

        stdout = proc.stdout + proc.stderr
        total, failures = _parse_pytest_counts(stdout)
        passed = proc.returncode == 0 and failures == 0 and total > 0
        return VerificationResult(passed, total, failures, stdout.strip())


def _parse_pytest_counts(output: str) -> tuple[int, int]:
    """Extract (total, failures) from pytest's summary line.

    Works whether or not the summary is wrapped in '=' decoration (the ``-q``
    formatter drops it, e.g. ``1 passed in 0.00s`` / ``1 failed in 0.01s``).
    """
    passed = failed = errors = 0
    for m in re.finditer(r"(\d+)\s+(passed|failed|errors?|xfailed|skipped)",
                         output):
        num, word = int(m.group(1)), m.group(2)
        if word == "passed":
            passed = num
        elif word == "failed":
            failed = num
        elif word.startswith("error"):
            errors = num
    total = passed + failed + errors
    return total, failed + errors
