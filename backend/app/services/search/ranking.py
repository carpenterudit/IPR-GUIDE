"""Explainable preliminary relevance ranking for retrieved prior-art candidates."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.analysis import ExtractedFeature
from app.models.invention import Invention
from app.schemas.discovery import GeneratedQueriesPayload, MatchedFeatureRef
from app.services.search.base import NormalizedSourceCandidate

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using", "based",
    "system", "method", "device", "invention", "proposed", "which", "their", "there",
    "have", "has", "are", "was", "were", "can", "will", "also", "such", "more",
    "than", "over", "under", "between", "through", "about", "while", "when", "used",
}


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    return {
        tok
        for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{2,}", text.lower())
        if tok not in _STOPWORDS and not tok.isdigit()
    }


@dataclass(frozen=True)
class RankedSourceCandidate:
    """Candidate source scored and explained against invention & extracted features."""

    candidate: NormalizedSourceCandidate
    rank_order: int
    relevance_score: float
    relevance_percent: int
    relevance_band: str
    score_explanation: str
    matched_features: list[MatchedFeatureRef]
    matched_keywords: list[str]


def rank_source_candidates(
    invention: Invention,
    candidates: list[NormalizedSourceCandidate],
    queries: GeneratedQueriesPayload,
    extracted_features: list[ExtractedFeature] | None = None,
    analysis_keywords: list[str] | None = None,
) -> list[RankedSourceCandidate]:
    """Compute explainable preliminary relevance scores (algorithmic estimate only)."""
    features = extracted_features or []

    # Prepare keyword universe
    kw_terms: list[str] = []
    seen_kw: set[str] = set()
    for raw in (
        list(analysis_keywords or [])
        + list(invention.keywords or [])
        + queries.primary_query.split()
    ):
        for tok in _tokens(str(raw)):
            if tok not in seen_kw:
                seen_kw.add(tok)
                kw_terms.append(tok)

    concept_tokens = _tokens(
        " ".join(
            part
            for part in (
                invention.title,
                invention.technical_field,
                invention.problem_statement,
                invention.proposed_solution,
                invention.description,
            )
            if part
        )
    )

    # Fallback feature representations from invention.key_features if M4 not run yet
    feature_specs: list[tuple[str, str, set[str]]] = []
    if features:
        for f in features:
            ftoks = _tokens(f"{f.feature_name} {f.feature_text}")
            if ftoks:
                feature_specs.append((f.feature_code, f.feature_name, ftoks))
    else:
        for idx, kf in enumerate((invention.key_features or []), start=1):
            ftoks = _tokens(str(kf))
            if ftoks:
                feature_specs.append((f"K{idx}", str(kf)[:100], ftoks))

    scored: list[RankedSourceCandidate] = []
    for cand in candidates:
        title_tokens = _tokens(cand.title)
        abstract_tokens = _tokens(cand.abstract)
        doc_tokens = title_tokens | abstract_tokens

        # 1. Keyword overlap (40%)
        matched_kw = [kw for kw in kw_terms if kw in doc_tokens]
        kw_ratio = len(matched_kw) / max(1, len(kw_terms))
        # Extra boost if keywords hit the title directly
        title_kw_hits = sum(1 for kw in kw_terms if kw in title_tokens)
        kw_score = min(1.0, kw_ratio * 0.8 + (title_kw_hits / max(1, len(kw_terms))) * 0.4)

        # 2. Feature similarity (40%)
        matched_feats: list[MatchedFeatureRef] = []
        feat_scores: list[float] = []
        for f_code, f_name, f_toks in feature_specs:
            overlap = sorted(f_toks & doc_tokens)
            ratio = len(overlap) / max(1, len(f_toks))
            if overlap and (len(overlap) >= 2 or ratio >= 0.3):
                matched_feats.append(
                    MatchedFeatureRef(
                        feature_code=f_code,
                        feature_name=f_name,
                        overlap_terms=overlap[:6],
                    )
                )
            feat_scores.append(min(1.0, ratio * 1.4))
        feature_score = (
            sum(feat_scores) / len(feat_scores)
            if feat_scores
            else kw_score
        )

        # 3. Technical concept overlap + metadata completeness (20%)
        concept_overlap = len(concept_tokens & doc_tokens)
        concept_ratio = min(1.0, (concept_overlap / max(1, min(len(concept_tokens), 12))) * 1.2)
        meta_bonus = 0.0
        if cand.abstract:
            meta_bonus += 0.5
        if cand.publication_date:
            meta_bonus += 0.25
        if cand.doi or cand.publication_number:
            meta_bonus += 0.25
        concept_meta_score = concept_ratio * 0.8 + meta_bonus * 0.2

        combined = min(
            1.0,
            max(0.0, 0.40 * kw_score + 0.40 * feature_score + 0.20 * concept_meta_score),
        )
        percent = int(round(combined * 100))
        if percent >= 60:
            band = "High"
        elif percent >= 30:
            band = "Moderate"
        else:
            band = "Low"

        reason_parts: list[str] = []
        if matched_feats:
            codes = ", ".join(mf.feature_code for mf in matched_feats[:4])
            reason_parts.append(f"Matched {len(matched_feats)} technical feature(s) ({codes})")
        if matched_kw:
            reason_parts.append(
                f"matched {len(matched_kw)} keyword(s) ({', '.join(matched_kw[:5])})"
            )
        if not cand.abstract:
            reason_parts.append("ranked using title/metadata only (abstract unavailable)")
        if not reason_parts:
            reason_parts.append("low lexical overlap across title and available metadata")

        explanation = (
            f"Algorithmic estimate ({percent}% — {band}): " + "; ".join(reason_parts) + "."
        )

        scored.append(
            RankedSourceCandidate(
                candidate=cand,
                rank_order=0,
                relevance_score=round(combined, 4),
                relevance_percent=percent,
                relevance_band=band,
                score_explanation=explanation,
                matched_features=matched_feats,
                matched_keywords=matched_kw[:10],
            )
        )

    scored.sort(key=lambda item: (-item.relevance_score, item.candidate.title.lower()))
    return [
        RankedSourceCandidate(
            candidate=item.candidate,
            rank_order=idx,
            relevance_score=item.relevance_score,
            relevance_percent=item.relevance_percent,
            relevance_band=item.relevance_band,
            score_explanation=item.score_explanation,
            matched_features=item.matched_features,
            matched_keywords=item.matched_keywords,
        )
        for idx, item in enumerate(scored, start=1)
    ]


def rank_standalone_candidates(
    query_text: str,
    candidates: list[NormalizedSourceCandidate],
) -> list[RankedSourceCandidate]:
    """Compute preliminary algorithmic relevance estimates for standalone keyword searches.

    Uses lexical token overlap against title/abstract plus metadata completeness without
    creating or consulting any Invention database record.
    """
    kw_terms: list[str] = []
    seen_kw: set[str] = set()
    for tok in _tokens(query_text):
        if tok not in seen_kw:
            seen_kw.add(tok)
            kw_terms.append(tok)

    scored: list[RankedSourceCandidate] = []
    for cand in candidates:
        title_tokens = _tokens(cand.title)
        abstract_tokens = _tokens(cand.abstract)
        doc_tokens = title_tokens | abstract_tokens

        matched_kw = [kw for kw in kw_terms if kw in doc_tokens]
        kw_ratio = len(matched_kw) / max(1, len(kw_terms))
        title_kw_hits = sum(1 for kw in kw_terms if kw in title_tokens)
        kw_score = min(1.0, kw_ratio * 0.75 + (title_kw_hits / max(1, len(kw_terms))) * 0.45)

        meta_bonus = 0.0
        if cand.abstract:
            meta_bonus += 0.5
        if cand.publication_date:
            meta_bonus += 0.25
        if cand.doi or cand.publication_number:
            meta_bonus += 0.25

        combined = min(1.0, max(0.0, 0.85 * kw_score + 0.15 * meta_bonus))
        percent = int(round(combined * 100))
        if percent >= 60:
            band = "High"
        elif percent >= 30:
            band = "Moderate"
        else:
            band = "Low"

        reason_parts: list[str] = []
        if matched_kw:
            reason_parts.append(
                f"matched {len(matched_kw)}/{max(1, len(kw_terms))} query term(s) ({', '.join(matched_kw[:6])})"
            )
        else:
            reason_parts.append("low direct query-term overlap across title/abstract")
        if title_kw_hits:
            reason_parts.append(f"{title_kw_hits} term(s) matched in title")
        if not cand.abstract:
            reason_parts.append("abstract unavailable from source metadata")

        explanation = (
            f"Preliminary algorithmic estimate ({percent}% — {band}): "
            + "; ".join(reason_parts)
            + "."
        )
        scored.append(
            RankedSourceCandidate(
                candidate=cand,
                rank_order=0,
                relevance_score=round(combined, 4),
                relevance_percent=percent,
                relevance_band=band,
                score_explanation=explanation,
                matched_features=[],
                matched_keywords=matched_kw[:10],
            )
        )

    scored.sort(key=lambda item: (-item.relevance_score, item.candidate.title.lower()))
    return [
        RankedSourceCandidate(
            candidate=item.candidate,
            rank_order=idx,
            relevance_score=item.relevance_score,
            relevance_percent=item.relevance_percent,
            relevance_band=item.relevance_band,
            score_explanation=item.score_explanation,
            matched_features=[],
            matched_keywords=item.matched_keywords,
        )
        for idx, item in enumerate(scored, start=1)
    ]
