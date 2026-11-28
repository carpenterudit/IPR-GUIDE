"""Generates structured search queries (exact phrases, keyword combos, synonyms, concepts)."""

from __future__ import annotations

import re
from collections import Counter

from app.models.analysis import ExtractedFeature
from app.models.invention import Invention
from app.schemas.discovery import GeneratedQueriesPayload

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using", "based",
    "system", "method", "device", "apparatus", "invention", "proposed", "provides",
    "which", "their", "there", "these", "those", "have", "has", "are", "was", "were",
    "can", "will", "also", "such", "more", "than", "over", "under", "between",
    "through", "about", "while", "when", "used", "use", "high", "low", "new",
    "novel", "improved", "smart", "adaptive", "automated",
}

# Controlled technical synonym dictionary for terminology-mismatch discovery
_SYNONYMS: dict[str, list[str]] = {
    "sensor": ["transducer", "detector", "probe"],
    "probe": ["sensor", "electrode", "transducer"],
    "drone": ["uav", "unmanned aerial vehicle", "rotorcraft"],
    "uav": ["drone", "unmanned aerial vehicle"],
    "solar": ["photovoltaic", "pv"],
    "battery": ["energy storage", "lithium-ion cell"],
    "wireless": ["telemetry", "radio frequency", "iot"],
    "lorawan": ["lpwan", "wireless telemetry"],
    "soil": ["agricultural", "subsurface", "moisture"],
    "water": ["aqueous", "desalination", "moisture"],
    "packaging": ["polymer film", "food preservation"],
    "biodegradable": ["compostable", "bio-based polymer"],
    "acoustic": ["noise cancellation", "sound attenuation"],
    "cooling": ["thermal management", "heat dissipation"],
    "glucose": ["glycemic", "blood sugar", "biosensor"],
    "inverter": ["power converter", "microgrid"],
}


def _tokenize(text: str) -> list[str]:
    return [
        tok
        for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{2,}", text.lower())
        if tok not in _STOPWORDS and not tok.isdigit()
    ]


def _dedupe_list(items: list[str], limit: int) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in items:
        cleaned = re.sub(r"\s+", " ", raw).strip()
        if not cleaned or cleaned.lower() in seen:
            continue
        seen.add(cleaned.lower())
        out.append(cleaned)
        if len(out) >= limit:
            break
    return out


def generate_search_queries(
    invention: Invention,
    extracted_features: list[ExtractedFeature] | None = None,
    analysis_keywords: list[str] | None = None,
) -> GeneratedQueriesPayload:
    """Build exact-phrase, keyword-combination, synonym-expanded, and concept queries."""
    features = extracted_features or []

    # Collect core phrases
    raw_phrases: list[str] = []
    if invention.title:
        raw_phrases.append(invention.title.strip())
    for feat in features[:4]:
        if feat.feature_name:
            raw_phrases.append(feat.feature_name.strip())
    for kf in (invention.key_features or [])[:4]:
        if isinstance(kf, str) and kf.strip():
            raw_phrases.append(kf.strip())

    exact_phrases = _dedupe_list(
        [f'"{p}"' for p in raw_phrases if len(p.split()) >= 2],
        limit=4,
    )

    # Collect ranked technical keywords
    explicit_kw: list[str] = []
    for k in (analysis_keywords or []):
        if isinstance(k, str) and k.strip():
            explicit_kw.append(k.strip().lower())
    for k in (invention.keywords or []):
        if isinstance(k, str) and k.strip():
            explicit_kw.append(k.strip().lower())

    corpus = " ".join(
        part
        for part in (
            invention.title,
            invention.technical_field,
            invention.problem_statement,
            invention.proposed_solution,
            invention.description,
            " ".join(f.feature_name + " " + f.feature_text for f in features),
        )
        if part
    )
    freq_tokens = [tok for tok, _ in Counter(_tokenize(corpus)).most_common(12)]
    keywords = _dedupe_list(explicit_kw + freq_tokens, limit=10)

    # Keyword combination queries
    combo_queries: list[str] = []
    if len(keywords) >= 3:
        combo_queries.append(" ".join(keywords[:5]))
    if len(keywords) >= 6:
        combo_queries.append(" ".join(keywords[:2] + keywords[4:7]))
    if invention.technical_field and keywords:
        combo_queries.append(f"{invention.technical_field.strip()} {' '.join(keywords[:3])}")
    combo_queries = _dedupe_list(combo_queries, limit=3)

    # Synonym-expanded queries
    synonym_queries: list[str] = []
    expanded_terms: list[str] = []
    for kw in keywords[:6]:
        for base_term, syns in _SYNONYMS.items():
            if base_term in kw.lower():
                expanded_terms.extend(syns[:2])
    expanded_terms = _dedupe_list(expanded_terms, limit=5)
    if expanded_terms:
        base_anchor = " ".join(keywords[:2]) if keywords else invention.title
        synonym_queries.append(f"{base_anchor} {' '.join(expanded_terms[:4])}".strip())
    if len(expanded_terms) >= 3 and len(keywords) >= 3:
        synonym_queries.append(f"{keywords[2]} {' '.join(expanded_terms[1:4])}".strip())
    synonym_queries = _dedupe_list(synonym_queries, limit=3)

    # Technical concept queries from problem + solution + features
    concept_queries: list[str] = []
    if invention.proposed_solution:
        sol_tokens = _dedupe_list(_tokenize(invention.proposed_solution), limit=6)
        if sol_tokens:
            concept_queries.append(" ".join(sol_tokens))
    if invention.problem_statement:
        prob_tokens = _dedupe_list(_tokenize(invention.problem_statement), limit=5)
        if prob_tokens:
            concept_queries.append(" ".join(prob_tokens))
    if features:
        feat_tokens = _dedupe_list(
            _tokenize(" ".join(f.feature_name for f in features[:3])),
            limit=6,
        )
        if feat_tokens:
            concept_queries.append(" ".join(feat_tokens))
    concept_queries = _dedupe_list(concept_queries, limit=3)

    # Clean primary query string suitable across OpenAlex/Crossref/arXiv
    primary_tokens = _dedupe_list(
        _tokenize(invention.title or "") + keywords[:5],
        limit=7,
    )
    primary_query = " ".join(primary_tokens) if primary_tokens else invention.title.strip()

    return GeneratedQueriesPayload(
        primary_query=primary_query,
        exact_phrase_queries=exact_phrases,
        keyword_combination_queries=combo_queries,
        synonym_expanded_queries=synonym_queries,
        technical_concept_queries=concept_queries,
    )
