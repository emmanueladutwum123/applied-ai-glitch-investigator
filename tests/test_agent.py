"""End-to-end tests for the agentic investigator loop."""
import json
from pathlib import Path

import pytest

from investigator.agent import GlitchInvestigator
from investigator.guardrails import GuardrailError

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def _sample(sample_id):
    manifest = json.loads((SAMPLES / "manifest.json").read_text())
    s = next(x for x in manifest["samples"] if x["id"] == sample_id)
    return (s, (SAMPLES / s["module_file"]).read_text(),
            (SAMPLES / s["test_file"]).read_text())


@pytest.fixture(scope="module")
def agent():
    return GlitchInvestigator()


@pytest.mark.parametrize("sample_id", ["inverted", "attempts", "parsing",
                                       "scoring"])
def test_auto_fixable_samples_are_fixed(agent, sample_id):
    meta, src, tests = _sample(sample_id)
    res = agent.investigate(report=meta["report"], source=src,
                            module_name=meta["module_name"], test_source=tests)
    assert res.fix_found, f"{sample_id}: expected a verified fix"
    assert res.diagnosed_pattern == meta["expected_pattern"]
    assert res.confidence > 0.5


def test_healthy_module_reports_no_bug(agent):
    meta, src, tests = _sample("clamping")
    res = agent.investigate(report=meta["report"], source=src,
                            module_name=meta["module_name"], test_source=tests)
    assert not res.fix_found
    assert res.diagnosed_pattern == "none"


def test_structural_bug_diagnosed_but_not_autopatched(agent):
    meta, src, tests = _sample("history")
    res = agent.investigate(report=meta["report"], source=src,
                            module_name=meta["module_name"], test_source=tests)
    assert not res.fix_found
    assert res.diagnosed_pattern == "mutable_default_argument"
    assert res.confidence_band in {"low", "very low"}


def test_guardrail_rejects_unparseable_source(agent):
    with pytest.raises(GuardrailError):
        agent.investigate(report="broken", source="def f(:\n",
                          module_name="m", test_source="def test(): pass\n")


def test_guardrail_rejects_blocked_import(agent):
    with pytest.raises(GuardrailError):
        agent.investigate(report="x", source="import os\ndef f():\n    return 1\n",
                          module_name="m", test_source="def test(): pass\n")
