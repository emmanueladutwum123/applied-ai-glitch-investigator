"""Guardrails: input validation and safety limits.

The agent executes candidate patches, so every input crosses a trust
boundary. These checks reject oversized, unparseable, or obviously unsafe
inputs *before* any code is run, and they cap how hard the agent is allowed
to work so a pathological input can never spin forever.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass

# Hard limits — deliberately small; this tool targets short game-logic modules.
MAX_SOURCE_CHARS = 20_000
MAX_REPORT_CHARS = 4_000
MAX_ITERATIONS = 40          # ceiling on candidate patches tried per run
VERIFY_TIMEOUT_SECONDS = 15  # per test-suite execution

# Import names we refuse to touch — running a patch that pulls these in a
# subprocess would be an obvious foot-gun for a code-repair toy.
_BLOCKED_IMPORTS = {"os", "sys", "subprocess", "socket", "shutil", "requests"}


class GuardrailError(ValueError):
    """Raised when an input violates a safety rule."""


@dataclass
class ValidationResult:
    ok: bool
    reason: str = ""


def validate_source(source: str) -> ValidationResult:
    """Validate a candidate source file to be investigated."""
    if not source or not source.strip():
        return ValidationResult(False, "source is empty")
    if len(source) > MAX_SOURCE_CHARS:
        return ValidationResult(
            False, f"source exceeds {MAX_SOURCE_CHARS} chars"
        )
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return ValidationResult(False, f"source does not parse: {exc}")

    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module.split(".")[0]]
        blocked = _BLOCKED_IMPORTS.intersection(names)
        if blocked:
            return ValidationResult(
                False, f"source imports blocked module(s): {sorted(blocked)}"
            )
    return ValidationResult(True)


def validate_report(report: str) -> ValidationResult:
    """Validate the natural-language bug report."""
    if report is None:
        return ValidationResult(False, "report is None")
    if len(report) > MAX_REPORT_CHARS:
        return ValidationResult(
            False, f"report exceeds {MAX_REPORT_CHARS} chars"
        )
    return ValidationResult(True)


def is_parseable(source: str) -> bool:
    """Cheap gate used before running any generated patch."""
    try:
        ast.parse(source)
        return True
    except SyntaxError:
        return False
