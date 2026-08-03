"""Tests for confidence scoring."""
from investigator.confidence import score_confidence


def test_verified_aligned_fix_is_high():
    c = score_confidence(retrieval_score=0.8, fix_found=True,
                         operator_aligned=True, candidates_tried=2)
    assert c.score >= 0.8
    assert c.band == "high"


def test_no_fix_is_capped_low():
    c = score_confidence(retrieval_score=0.9, fix_found=False,
                         operator_aligned=False, candidates_tried=40)
    assert c.score < 0.55
    assert c.band in {"low", "very low", "medium"}


def test_fix_beats_no_fix_all_else_equal():
    with_fix = score_confidence(retrieval_score=0.5, fix_found=True,
                                operator_aligned=True, candidates_tried=1)
    without = score_confidence(retrieval_score=0.5, fix_found=False,
                               operator_aligned=False, candidates_tried=1)
    assert with_fix.score > without.score
