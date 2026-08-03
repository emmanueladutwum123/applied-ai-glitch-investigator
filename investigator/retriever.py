"""Retrieval-Augmented Generation: the retriever half.

Loads the Markdown glitch-pattern documents in ``knowledge_base/`` and ranks
them against a query (the bug report + the suspect source code) using a
self-contained TF-IDF cosine similarity. No network calls and no heavy ML
dependencies, so the whole pipeline is deterministic and reproducible.

The retrieved document drives two things downstream:
  * the *grounded explanation* the diagnoser writes, and
  * the *repair operators* the agent tries first.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

KB_DIR = Path(__file__).resolve().parent / "knowledge_base"

_TOKEN_RE = re.compile(r"[a-z_]+")
# Words too generic to carry retrieval signal.
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "when", "your", "are", "was",
    "but", "not", "has", "have", "into", "then", "than", "each", "them", "its",
    "a", "an", "of", "to", "is", "it", "on", "in", "or", "if", "be", "as",
}


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower())
            if len(t) > 2 and t not in _STOPWORDS]


@dataclass
class KBDocument:
    pattern_id: str
    title: str
    severity: str
    repair_operators: list[str]
    keywords: list[str]
    body: str
    path: Path
    tokens: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        # Keywords are weighted by repetition so they dominate the profile.
        return f"{self.title} {' '.join(self.keywords) * 3} {self.body}"


@dataclass
class RetrievalResult:
    document: KBDocument
    score: float


def _parse_front_matter(raw: str) -> tuple[dict, str]:
    """Split a tiny YAML-ish front-matter block from the Markdown body."""
    if not raw.startswith("---"):
        return {}, raw
    _, fm, body = raw.split("---", 2)
    meta: dict = {}
    for line in fm.strip().splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if value.startswith("[") and value.endswith("]"):
            items = [v.strip() for v in value[1:-1].split(",") if v.strip()]
            meta[key] = items
        else:
            meta[key] = value
    return meta, body.strip()


class KnowledgeRetriever:
    """A small TF-IDF retriever over the glitch-pattern knowledge base."""

    def __init__(self, kb_dir: Path | str = KB_DIR):
        self.kb_dir = Path(kb_dir)
        self.documents: list[KBDocument] = []
        self._idf: dict[str, float] = {}
        self._load()
        self._fit()

    # -- corpus loading -------------------------------------------------
    def _load(self) -> None:
        for md in sorted(self.kb_dir.glob("*.md")):
            meta, body = _parse_front_matter(md.read_text(encoding="utf-8"))
            doc = KBDocument(
                pattern_id=meta.get("pattern_id", md.stem),
                title=meta.get("title", md.stem),
                severity=meta.get("severity", "unknown"),
                repair_operators=meta.get("repair_operators", []),
                keywords=[k.strip() for k in _split_keywords(meta)],
                body=body,
                path=md,
            )
            doc.tokens = _tokenize(doc.text)
            self.documents.append(doc)
        if not self.documents:
            raise FileNotFoundError(f"no knowledge-base docs in {self.kb_dir}")

    def _fit(self) -> None:
        n = len(self.documents)
        df: Counter = Counter()
        for doc in self.documents:
            for term in set(doc.tokens):
                df[term] += 1
        # Smoothed inverse document frequency.
        self._idf = {t: math.log((1 + n) / (1 + c)) + 1.0
                     for t, c in df.items()}

    # -- vectorisation --------------------------------------------------
    def _vector(self, tokens: list[str]) -> dict[str, float]:
        counts = Counter(tokens)
        total = sum(counts.values()) or 1
        return {t: (c / total) * self._idf.get(t, 0.0)
                for t, c in counts.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if not a or not b:
            return 0.0
        shared = set(a) & set(b)
        dot = sum(a[t] * b[t] for t in shared)
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)

    # -- public API -----------------------------------------------------
    def retrieve(self, query: str, top_k: int = 3) -> list[RetrievalResult]:
        """Return the top-k patterns most similar to ``query``."""
        q_vec = self._vector(_tokenize(query))
        scored = [
            RetrievalResult(doc, self._cosine(q_vec, self._vector(doc.tokens)))
            for doc in self.documents
        ]
        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]


def _split_keywords(meta: dict) -> list[str]:
    kw = meta.get("keywords", [])
    if isinstance(kw, list):
        # Front-matter parsed keywords as a bracket list already.
        return kw
    return [k.strip() for k in str(kw).split(",") if k.strip()]
