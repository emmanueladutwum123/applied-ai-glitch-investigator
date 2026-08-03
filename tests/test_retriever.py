"""Tests for the RAG retriever."""
from investigator.retriever import KnowledgeRetriever


def test_loads_all_patterns():
    r = KnowledgeRetriever()
    ids = {d.pattern_id for d in r.documents}
    assert {"inverted_comparison", "off_by_one", "unhandled_input",
            "accumulator_overwrite", "mutable_default_argument"} <= ids


def test_retrieves_inverted_for_backwards_hint():
    r = KnowledgeRetriever()
    hits = r.retrieve("the guessing game gives backwards hints, too high "
                      "when it should say too low", top_k=3)
    assert hits[0].document.pattern_id == "inverted_comparison"
    assert hits[0].score > 0


def test_retrieves_unhandled_input_for_crash():
    r = KnowledgeRetriever()
    hits = r.retrieve("app crashes with a ValueError when the player types "
                      "letters instead of a number", top_k=3)
    assert hits[0].document.pattern_id == "unhandled_input"


def test_scores_are_sorted_descending():
    r = KnowledgeRetriever()
    hits = r.retrieve("off by one boundary attempt limit", top_k=5)
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
