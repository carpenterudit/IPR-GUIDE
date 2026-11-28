"""Deterministic text normalization and TF-IDF cosine similarity engine (baseline & fallback)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from app.services.ai.base import _is_evidence_grounded

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using", "based",
    "system", "method", "device", "invention", "present", "proposed", "provides",
    "which", "wherein", "comprising", "have", "has", "are", "was", "were", "can",
    "will", "also", "such", "their", "there", "these", "those", "more", "than",
    "over", "under", "between", "through", "about", "while", "when", "used", "use",
    "data", "one", "two", "document", "title", "paper", "study", "approach", "work",
    "not", "but", "may", "each", "both", "any", "other", "all", "its", "per",
}

_SHORT_TECH_ALLOWLIST = {"ai", "ml", "rf", "ph", "ec", "dc", "ac", "3d", "2d", "5g", "ir", "uv"}

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def normalize_technical_text(text: str | None) -> str:
    """Sanitize control bytes, strip markup, collapse whitespace, and normalize hyphen spacing."""
    if not text:
        return ""
    cleaned = _HTML_TAG_RE.sub(" ", text)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def tokenize_technical_terms(text: str | None) -> list[str]:
    """Extract normalized domain-relevant tokens preserving technical compounds."""
    cleaned = normalize_technical_text(text).lower()
    if not cleaned:
        return []
    raw_tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", cleaned)
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in _STOPWORDS or tok.isdigit():
            continue
        if len(tok) >= 3 or tok in _SHORT_TECH_ALLOWLIST:
            tokens.append(tok)
    return tokens


def split_sentences(text: str | None) -> list[str]:
    """Split normalized technical prose into non-trivial sentences."""
    cleaned = normalize_technical_text(text)
    if not cleaned:
        return []
    parts = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    return [p.strip() for p in parts if len(p.strip()) >= 12]


@dataclass(frozen=True)
class TfidfSimilarityResult:
    """Explainable TF-IDF cosine result with top contributing shared terms."""

    score: float
    shared_terms: list[str]
    sufficient_input: bool


class TfidfVectorizerIndex:
    """Pure-Python smoothed TF-IDF vectorizer and cosine similarity scorer."""

    def __init__(self, corpus_texts: list[str]) -> None:
        tokenized_docs = [tokenize_technical_terms(doc) for doc in corpus_texts]
        non_empty_docs = [toks for toks in tokenized_docs if toks]
        n_docs = max(1, len(non_empty_docs))

        df: Counter[str] = Counter()
        for toks in non_empty_docs:
            df.update(set(toks))

        # Smoothed IDF ensures single-document vocab terms remain non-zero
        self._idf: dict[str, float] = {
            term: math.log((n_docs + 1.0) / (count + 1.0)) + 1.0
            for term, count in df.items()
        }

    def vectorize(self, text: str | None) -> dict[str, float]:
        tokens = tokenize_technical_terms(text)
        if not tokens:
            return {}
        tf = Counter(tokens)
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for term, count in tf.items():
            sublinear_tf = 1.0 + math.log(count)
            idf = self._idf.get(term, math.log(2.0) + 1.0)
            weight = sublinear_tf * idf
            vec[term] = weight
            norm_sq += weight * weight
        norm = math.sqrt(norm_sq)
        if norm <= 0.0:
            return {}
        return {term: val / norm for term, val in vec.items()}

    def cosine_similarity(self, text_a: str | None, text_b: str | None) -> TfidfSimilarityResult:
        tokens_a = tokenize_technical_terms(text_a)
        tokens_b = tokenize_technical_terms(text_b)
        if not tokens_a or not tokens_b:
            return TfidfSimilarityResult(score=0.0, shared_terms=[], sufficient_input=False)

        vec_a = self.vectorize(text_a)
        vec_b = self.vectorize(text_b)
        if not vec_a or not vec_b:
            return TfidfSimilarityResult(score=0.0, shared_terms=[], sufficient_input=False)

        contributions: list[tuple[str, float]] = []
        dot = 0.0
        for term, wt_a in vec_a.items():
            wt_b = vec_b.get(term)
            if wt_b is not None:
                prod = wt_a * wt_b
                dot += prod
                contributions.append((term, prod))

        contributions.sort(key=lambda item: item[1], reverse=True)
        clamped = min(1.0, max(0.0, round(dot, 4)))
        sufficient = len(tokens_a) >= 2 and len(tokens_b) >= 2
        return TfidfSimilarityResult(
            score=clamped,
            shared_terms=[term for term, _ in contributions[:8]],
            sufficient_input=sufficient,
        )


def select_best_grounded_sentence(
    query_text: str,
    source_title: str | None,
    source_abstract: str | None,
    idf_index: TfidfVectorizerIndex | None = None,
) -> tuple[str | None, float]:
    """Return the most relevant verbatim sentence from verified source text, or None if ungrounded."""
    candidates: list[str] = []
    if source_abstract:
        candidates.extend(split_sentences(source_abstract))
    if source_title:
        cleaned_title = normalize_technical_text(source_title)
        if len(cleaned_title) >= 12:
            candidates.append(cleaned_title)

    if not candidates:
        return None, 0.0

    index = idf_index or TfidfVectorizerIndex([query_text, *candidates])
    best_sentence: str | None = None
    best_score = 0.0

    corpus_norm = " ".join(
        normalize_technical_text(part) for part in (source_title, source_abstract) if part
    ).lower()

    query_tokens = set(tokenize_technical_terms(query_text))
    for sent in candidates:
        res = index.cosine_similarity(query_text, sent)
        overlap_count = len(query_tokens & set(tokenize_technical_terms(sent)))
        if (res.score >= 0.10 or overlap_count >= 2) and res.score > best_score:
            if _is_evidence_grounded(sent, corpus_norm):
                best_score = res.score
                best_sentence = sent[:420]

    return best_sentence, best_score
