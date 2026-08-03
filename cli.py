#!/usr/bin/env python3
"""Command-line entry point for the AI Glitch Investigator.

Investigate a single glitch: give it a bug report, the suspect module, and an
oracle test file. The agent retrieves the matching glitch pattern, generates
and tests candidate fixes, and prints a grounded diagnosis, a verified patch
(if found), and a confidence score.

Examples
--------
Run against a bundled sample:
    python cli.py --sample inverted

Run against your own files:
    python cli.py --report "hints are backwards" \\
        --module samples/inverted.py --module-name inverted \\
        --tests samples/inverted_test.py

Emit machine-readable JSON (for logs / CI):
    python cli.py --sample parsing --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from investigator.agent import GlitchInvestigator
from investigator.guardrails import GuardrailError

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def _load_sample(sample_id: str) -> dict:
    manifest = json.loads((SAMPLES_DIR / "manifest.json").read_text())
    for s in manifest["samples"]:
        if s["id"] == sample_id:
            return s
    ids = ", ".join(s["id"] for s in manifest["samples"])
    raise SystemExit(f"unknown sample '{sample_id}'. Available: {ids}")


def _print_human(result) -> None:
    print("\n" + "=" * 70)
    print("  AI GLITCH INVESTIGATOR — REPORT")
    print("=" * 70)
    print(f"\nDiagnosed pattern : {result.diagnosed_pattern}")
    print(f"Fix found         : {'YES' if result.fix_found else 'NO'}")
    print(f"Confidence        : {result.confidence} ({result.confidence_band})")
    print(f"Candidates tried  : {result.candidates_tried}")
    print(f"Oracle result     : {result.verification_summary}")
    print(f"Diagnosis backend : {result.diagnosis_backend}")
    print(f"Elapsed           : {result.elapsed_seconds}s")

    print("\n--- Diagnosis " + "-" * 56)
    print(result.diagnosis)

    if result.fix_found:
        print("\n--- Verified patch " + "-" * 51)
        print(f"(operator: {result.winning_operator} — "
              f"{result.fix_description})\n")
        print(result.fixed_source)

    print("\n--- Agent trace " + "-" * 54)
    for i, s in enumerate(result.steps, 1):
        print(f"{i:>2}. {s}")
    print("=" * 70 + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", help="id of a bundled sample to investigate")
    parser.add_argument("--report", help="natural-language bug report")
    parser.add_argument("--module", help="path to the suspect .py module")
    parser.add_argument("--module-name",
                        help="import name of the module (defaults to file stem)")
    parser.add_argument("--tests", help="path to the oracle pytest file")
    parser.add_argument("--backend", choices=["offline", "claude"],
                        default="offline",
                        help="diagnosis backend (claude requires ANTHROPIC_API_KEY)")
    parser.add_argument("--json", action="store_true",
                        help="emit the result as JSON")
    args = parser.parse_args(argv)

    if args.sample:
        sample = _load_sample(args.sample)
        report = sample["report"]
        module_name = sample["module_name"]
        source = (SAMPLES_DIR / sample["module_file"]).read_text()
        test_source = (SAMPLES_DIR / sample["test_file"]).read_text()
    else:
        missing = [f for f in ("report", "module", "tests")
                   if getattr(args, f) is None]
        if missing:
            parser.error("provide --sample, or all of --report/--module/--tests "
                         f"(missing: {', '.join(missing)})")
        report = args.report
        module_path = Path(args.module)
        source = module_path.read_text()
        module_name = args.module_name or module_path.stem
        test_source = Path(args.tests).read_text()

    investigator = GlitchInvestigator(diagnosis_backend=args.backend)
    try:
        result = investigator.investigate(
            report=report, source=source, module_name=module_name,
            test_source=test_source)
    except GuardrailError as exc:
        print(f"guardrail blocked this investigation: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        _print_human(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
