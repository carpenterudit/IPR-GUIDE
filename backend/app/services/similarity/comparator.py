"""Modular invention vs. prior-art comparison engine with strict evidence grounding."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.models.analysis import Analysis, ExtractedFeature, SourceDocument
from app.models.invention import Document, Invention
from app.schemas.comparison import (
    ConfidenceLevel,
    EvidenceReferenceItem,
    FeatureComparisonItem,
    FeatureOverlapStatus,
    SimilarityBand,
)
from app.services.similarity.embeddings import (
    BaseEmbeddingProvider,
    compute_source_embedding_similarities,
)
from app.services.similarity.gemini_comparator import run_gemini_source_comparison
from app.services.similarity.tfidf import (
    TfidfVectorizerIndex,
    normalize_technical_text,
    select_best_grounded_sentence,
    split_sentences,
    tokenize_technical_terms,
)


@dataclass(frozen=True)
class FeatureSpec:
    """Normalized invention feature unit used for feature-by-feature comparison."""

    code: str
    name: str
    description: str
    category: str


@dataclass
class InventionComparisonProfile:
    """Normalized invention context built from submission fields, docs, and M4 analysis."""

    invention: Invention
    analysis: Analysis | None
    features: list[FeatureSpec]
    keywords: list[str]
    concepts: list[str]
    problem_solution_text: str
    full_technical_text: str
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ComputedComparisonDraft:
    """Unsaved comparison output ready for PostgreSQL persistence and API serialization."""

    source: SourceDocument
    rank_order: int
    overall_similarity_score: float
    model_estimate_percent: int
    similarity_band: SimilarityBand
    comparison_method: str
    provider_used: str
    confidence_indicator: ConfidenceLevel
    feature_similarity_score: float
    problem_solution_score: float
    keyword_concept_score: float
    findings: str
    feature_comparisons: list[FeatureComparisonItem]
    differing_features: list[str]
    overlapping_concepts: list[str]
    further_investigation: list[str]
    evidence_excerpts: list[str]
    evidence_references: list[EvidenceReferenceItem]
    is_ai_generated: bool


@dataclass(frozen=True)
class ComparisonEngineOutput:
    """Complete output of comparing an invention against candidate prior-art sources."""

    profile: InventionComparisonProfile
    comparisons: list[ComputedComparisonDraft]
    comparison_method: str
    provider_used: str
    is_fallback: bool
    warnings: list[str] = field(default_factory=list)


def build_invention_profile(
    invention: Invention,
    analysis: Analysis | None,
    completed_docs: list[Document],
) -> InventionComparisonProfile:
    """Compile normalized text, extracted features, problem/solution, and concepts safely."""
    warnings: list[str] = []

    extracted_features = list(analysis.extracted_features or []) if analysis else []
    features: list[FeatureSpec] = []
    if extracted_features:
        ordered = sorted(
            extracted_features,
            key=lambda f: (
                int(f.feature_code[1:])
                if f.feature_code.startswith("F") and f.feature_code[1:].isdigit()
                else 999,
                str(f.feature_id),
            ),
        )
        for f in ordered:
            features.append(
                FeatureSpec(
                    code=f.feature_code,
                    name=normalize_technical_text(f.feature_name),
                    description=normalize_technical_text(f.feature_text),
                    category=f.feature_type,
                )
            )
    elif invention.key_features:
        warnings.append(
            "Formal M4 feature extraction was not found; comparing using invention key_features."
        )
        for idx, kf in enumerate(invention.key_features[:10], start=1):
            cleaned = normalize_technical_text(str(kf))
            if cleaned:
                features.append(
                    FeatureSpec(
                        code=f"K{idx}",
                        name=cleaned[:100],
                        description=cleaned,
                        category="core_feature",
                    )
                )
    else:
        fallback_sents = split_sentences(
            " ".join(
                p
                for p in (invention.proposed_solution, invention.description)
                if p
            )
        )
        if fallback_sents:
            warnings.append(
                "No extracted features or key_features present; derived comparison units from submission prose."
            )
            for idx, sent in enumerate(fallback_sents[:5], start=1):
                features.append(
                    FeatureSpec(
                        code=f"S{idx}",
                        name=" ".join(sent.split()[:7])[:100],
                        description=sent,
                        category="core_feature",
                    )
                )
        else:
            warnings.append(
                "Insufficient feature descriptions provided; feature-level comparison is limited."
            )

    structured: dict[str, Any] = (
        dict(analysis.structured_extraction or {}) if analysis and analysis.structured_extraction else {}
    )
    prob = normalize_technical_text(
        str(structured.get("technical_problem") or invention.problem_statement or "")
    )
    sol = normalize_technical_text(
        str(structured.get("proposed_solution") or invention.proposed_solution or "")
    )
    mech = normalize_technical_text(str(structured.get("working_mechanism") or ""))
    problem_solution_text = " ".join(p for p in (prob, sol, mech) if p).strip()

    keywords: list[str] = []
    seen_kw: set[str] = set()
    raw_kw_sources = (
        list(analysis.search_keywords or []) if analysis and isinstance(analysis.search_keywords, list) else []
    ) + list(invention.keywords or []) + list(structured.get("technical_keywords") or [])
    for item in raw_kw_sources:
        cleaned = normalize_technical_text(str(item))
        if cleaned and cleaned.lower() not in seen_kw:
            seen_kw.add(cleaned.lower())
            keywords.append(cleaned)

    concepts: list[str] = []
    seen_c: set[str] = set()
    for raw_c in list(structured.get("possible_applications") or []) + list(
        structured.get("technical_advantages") or []
    ):
        cleaned = normalize_technical_text(str(raw_c))
        if cleaned and cleaned.lower() not in seen_c:
            seen_c.add(cleaned.lower())
            concepts.append(cleaned)
    if invention.technical_field:
        tf = normalize_technical_text(invention.technical_field)
        if tf and tf.lower() not in seen_c:
            concepts.insert(0, tf)

    doc_snippets = [
        normalize_technical_text(d.extracted_text)[:3000]
        for d in completed_docs
        if d.extracted_text and d.extracted_text.strip()
    ]
    full_parts = [
        normalize_technical_text(invention.title),
        normalize_technical_text(invention.technical_field),
        problem_solution_text,
        normalize_technical_text(invention.description),
        normalize_technical_text(invention.advantages),
        " ".join(f"{f.name} {f.description}" for f in features),
        " ".join(keywords),
        " ".join(doc_snippets),
    ]
    full_technical_text = " ".join(p for p in full_parts if p).strip()

    return InventionComparisonProfile(
        invention=invention,
        analysis=analysis,
        features=features,
        keywords=keywords,
        concepts=concepts,
        problem_solution_text=problem_solution_text,
        full_technical_text=full_technical_text,
        warnings=warnings,
    )


def _score_band(score: float) -> tuple[int, SimilarityBand]:
    pct = max(0, min(100, int(round(score * 100))))
    if pct >= 60:
        return pct, "High"
    if pct >= 30:
        return pct, "Moderate"
    return pct, "Low"


def _source_citation_label(source: SourceDocument) -> str:
    if source.doi:
        return f"{source.source_provider} (DOI: {source.doi})"
    if source.publication_number:
        return f"{source.source_provider} ({source.publication_number})"
    return f"{source.source_provider}: {source.title[:80]}"


async def compare_invention_against_sources(
    invention: Invention,
    sources: list[SourceDocument],
    analysis: Analysis | None = None,
    completed_docs: list[Document] | None = None,
    settings: Settings | None = None,
    use_embeddings: bool = True,
    use_gemini: bool = False,
    embedding_provider_override: BaseEmbeddingProvider | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> ComparisonEngineOutput:
    """Run TF-IDF baseline + optional embeddings + optional Gemini comparison with strict grounding."""
    cfg = settings or get_settings()
    profile = build_invention_profile(
        invention=invention,
        analysis=analysis,
        completed_docs=completed_docs or [],
    )
    warnings = list(profile.warnings)

    # Deduplicate source list cleanly preserving input order
    unique_sources: list[SourceDocument] = []
    seen_source_ids: set[Any] = set()
    for src in sources:
        if src.source_id not in seen_source_ids:
            seen_source_ids.add(src.source_id)
            unique_sources.append(src)

    if not unique_sources:
        warnings.append(
            "No prior-art source documents were available for comparison. Run Prior Art Discovery first to compare external publications."
        )
        return ComparisonEngineOutput(
            profile=profile,
            comparisons=[],
            comparison_method="tfidf_cosine",
            provider_used="deterministic_tfidf",
            is_fallback=False,
            warnings=warnings,
        )

    if len(tokenize_technical_terms(profile.full_technical_text)) < 3:
        warnings.append(
            "Invention text contains insufficient technical terms for meaningful similarity estimation."
        )

    source_texts_by_id: dict[str, str] = {}
    corpus_docs: list[str] = [profile.full_technical_text, profile.problem_solution_text]
    for f in profile.features:
        corpus_docs.append(f"{f.name} {f.description}")
    for src in unique_sources:
        combined_src = " ".join(
            normalize_technical_text(p) for p in (src.title, src.abstract) if p
        ).strip()
        source_texts_by_id[str(src.source_id)] = combined_src
        if combined_src:
            corpus_docs.append(combined_src)

    idf_index = TfidfVectorizerIndex(corpus_docs)

    # Optional Embedding layer (auto-falls back cleanly if disabled/unavailable/invalid)
    emb_outcome_sims: dict[str, float] = {}
    emb_provider_used: str | None = None
    emb_fallback = False
    if use_embeddings and (cfg.embedding_provider != "none" or embedding_provider_override is not None):
        emb_outcome = await compute_source_embedding_similarities(
            invention_text=profile.full_technical_text,
            source_texts_by_id=source_texts_by_id,
            settings=cfg,
            provider_override=embedding_provider_override,
            http_client=http_client,
        )
        emb_outcome_sims = emb_outcome.similarities
        emb_provider_used = emb_outcome.provider_used
        emb_fallback = emb_outcome.is_fallback
        warnings.extend(emb_outcome.warnings)

    # Optional Gemini semantic layer ONLY when explicitly enabled AND requested
    gemini_enabled = bool(use_gemini and cfg.enable_gemini_semantic_comparison)
    if use_gemini and not cfg.enable_gemini_semantic_comparison:
        warnings.append(
            "Gemini semantic comparison was requested, but ENABLE_GEMINI_SEMANTIC_COMPARISON is disabled; using deterministic comparison."
        )

    drafts: list[ComputedComparisonDraft] = []
    gemini_provider_tag: str | None = None

    for src in unique_sources:
        src_id_str = str(src.source_id)
        src_full = source_texts_by_id.get(src_id_str, "")
        src_title_clean = normalize_technical_text(src.title)
        src_abs_clean = normalize_technical_text(src.abstract)
        has_abstract = len(tokenize_technical_terms(src_abs_clean)) >= 5
        src_tokens = set(tokenize_technical_terms(src_full))

        # 1. Document-level TF-IDF cosine
        doc_res = idf_index.cosine_similarity(profile.full_technical_text, src_full)

        # 2. Problem / Solution TF-IDF cosine
        ps_res = idf_index.cosine_similarity(profile.problem_solution_text, src_full)

        # 3. Keyword & Concept overlap + TF-IDF
        kw_corpus = " ".join(profile.keywords + profile.concepts)
        kw_tfidf = idf_index.cosine_similarity(kw_corpus, src_full)
        matched_keywords = [
            kw
            for kw in profile.keywords
            if set(tokenize_technical_terms(kw)) & src_tokens
        ]
        kw_hit_ratio = (
            len(matched_keywords) / max(1, len(profile.keywords))
            if profile.keywords
            else kw_tfidf.score
        )
        keyword_concept_score = round(
            min(1.0, 0.55 * kw_tfidf.score + 0.45 * kw_hit_ratio), 4
        )

        # 4. Feature-by-feature comparison
        feature_items: list[FeatureComparisonItem] = []
        feat_scores: list[float] = []
        differing_features: list[str] = []
        verified_excerpts: list[str] = []
        seen_excerpts: set[str] = set()
        citation_label = _source_citation_label(src)

        for feat in profile.features:
            f_query = f"{feat.name}. {feat.description}".strip()
            f_tfidf = idf_index.cosine_similarity(f_query, src_full)
            f_tokens = set(tokenize_technical_terms(f_query))
            overlap_terms = sorted(f_tokens & src_tokens)
            token_ratio = len(overlap_terms) / max(1, len(f_tokens)) if f_tokens else 0.0

            grounded_sent, sent_score = select_best_grounded_sentence(
                query_text=f_query,
                source_title=src_title_clean,
                source_abstract=src_abs_clean,
                idf_index=idf_index,
            )

            f_score = round(
                min(1.0, 0.50 * f_tfidf.score + 0.30 * token_ratio + 0.20 * sent_score),
                4,
            )
            feat_scores.append(f_score)

            status: FeatureOverlapStatus
            if not src_tokens or (not has_abstract and f_score < 0.22):
                status = "insufficient_source_detail"
                explanation = (
                    "Source metadata lacks a detailed abstract or matching technical terms to verify overlap for this feature."
                )
            elif f_score >= 0.35 or len(overlap_terms) >= 3:
                status = "similar"
                explanation = (
                    f"Source text shares technical terminology ({', '.join(overlap_terms[:5])}) aligned with {feat.code}."
                )
            elif f_score >= 0.14 or len(overlap_terms) >= 1:
                status = "partially_overlapping"
                explanation = (
                    f"Partial conceptual overlap observed on {', '.join(overlap_terms[:4]) or 'related terms'}."
                )
            else:
                status = "different"
                explanation = (
                    "No substantive term overlap observed in the retrieved source title/abstract."
                )
                differing_features.append(
                    f"{feat.code} ({feat.name}): not evidenced in retrieved source abstract."
                )

            if grounded_sent and status in {"similar", "partially_overlapping"}:
                if grounded_sent not in seen_excerpts:
                    seen_excerpts.add(grounded_sent)
                    verified_excerpts.append(grounded_sent)

            feature_items.append(
                FeatureComparisonItem(
                    feature_code=feat.code,
                    feature_name=feat.name,
                    similarity_score=f_score,
                    overlap_status=status,
                    explanation=explanation,
                    matched_terms=overlap_terms[:6],
                    source_evidence=grounded_sent if status in {"similar", "partially_overlapping"} else None,
                    evidence_reference=citation_label if (grounded_sent and status in {"similar", "partially_overlapping"}) else None,
                )
            )

        feature_similarity_score = (
            round(sum(feat_scores) / len(feat_scores), 4)
            if feat_scores
            else doc_res.score
        )

        tfidf_composite = min(
            1.0,
            max(
                0.0,
                0.40 * doc_res.score
                + 0.35 * feature_similarity_score
                + 0.15 * ps_res.score
                + 0.10 * keyword_concept_score,
            ),
        )

        # Combine with dense embedding similarity when available
        emb_score = emb_outcome_sims.get(src_id_str)
        if emb_score is not None:
            w_sum = max(1e-6, cfg.similarity_tfidf_weight + cfg.similarity_embedding_weight)
            w_t = cfg.similarity_tfidf_weight / w_sum
            w_e = cfg.similarity_embedding_weight / w_sum
            overall_score = round(min(1.0, max(0.0, w_t * tfidf_composite + w_e * emb_score)), 4)
            row_method = "hybrid_tfidf_embedding"
            row_provider = f"tfidf+{emb_provider_used}"
        else:
            overall_score = round(tfidf_composite, 4)
            row_method = "tfidf_cosine"
            row_provider = "deterministic_tfidf"

        overlapping_concepts = list(
            dict.fromkeys(
                doc_res.shared_terms[:6] + matched_keywords[:5]
            )
        )[:8]

        further_investigation: list[str] = []
        if not has_abstract:
            further_investigation.append(
                "Retrieve full publication text/claims because only title metadata was available."
            )
        similar_codes = [f.feature_code for f in feature_items if f.overlap_status == "similar"]
        if similar_codes:
            further_investigation.append(
                f"Compare full implementation details for overlapping features ({', '.join(similar_codes[:4])}) against the complete source paper/patent."
            )
        if differing_features:
            further_investigation.append(
                "Verify whether differing technical features appear in non-abstract claim sections of the reference."
            )

        # Build deterministic explanation
        sim_pct, band = _score_band(overall_score)
        findings_parts = [
            f"Algorithmic similarity estimate: {sim_pct}% ({band}) using {row_method}."
        ]
        if similar_codes:
            findings_parts.append(
                f"Similar technical concepts observed for feature(s) {', '.join(similar_codes[:4])}."
            )
        if overlapping_concepts:
            findings_parts.append(
                f"Shared key terms: {', '.join(overlapping_concepts[:6])}."
            )
        if not has_abstract:
            findings_parts.append(
                "Low-confidence assessment: source abstract was missing or too short; full source text could not be compared."
            )
        elif differing_features:
            findings_parts.append(
                f"{len(differing_features)} invention feature(s) were not evidenced in the retrieved abstract."
            )
        findings_text = " ".join(findings_parts)

        # Optional Gemini comparison layer (ONLY if explicitly enabled)
        row_is_ai = False
        if gemini_enabled:
            gem = await run_gemini_source_comparison(
                invention_summary_text=profile.full_technical_text,
                source_title=src.title,
                source_abstract=src.abstract,
                settings=cfg,
                http_client=http_client,
            )
            warnings.extend(gem.warnings)
            if gem.payload is not None:
                row_is_ai = True
                gemini_provider_tag = gem.provider_used
                row_method = (
                    "gemini_semantic_plus_embedding"
                    if emb_score is not None
                    else "gemini_semantic_plus_tfidf"
                )
                row_provider = gem.provider_used or row_provider
                findings_text = gem.payload.narrative_explanation
                if gem.payload.overlapping_concepts:
                    overlapping_concepts = list(
                        dict.fromkeys(gem.payload.overlapping_concepts + overlapping_concepts)
                    )[:10]
                if gem.payload.differing_aspects:
                    differing_features = list(
                        dict.fromkeys(gem.payload.differing_aspects + differing_features)
                    )[:8]
                if gem.payload.further_investigation:
                    further_investigation = list(
                        dict.fromkeys(gem.payload.further_investigation + further_investigation)
                    )[:6]
                for vq in gem.verified_quotes:
                    if vq not in seen_excerpts:
                        seen_excerpts.add(vq)
                        verified_excerpts.append(vq)

        # Build verified evidence references (never unverified!)
        evidence_refs: list[EvidenceReferenceItem] = []
        if not verified_excerpts:
            fallback_sent, _ = select_best_grounded_sentence(
                query_text=profile.full_technical_text,
                source_title=src_title_clean,
                source_abstract=src_abs_clean,
                idf_index=idf_index,
            )
            if fallback_sent:
                verified_excerpts.append(fallback_sent)

        for ex in verified_excerpts[:4]:
            evidence_refs.append(
                EvidenceReferenceItem(
                    reference_type="source_document",
                    title=src.title[:200],
                    provider=src.source_provider,
                    publication_number_or_doi=src.doi or src.publication_number,
                    url=src.source_url,
                    excerpt=ex,
                    verified=True,
                )
            )

        # Confidence indicator based on metadata completeness & method
        if not has_abstract or not doc_res.sufficient_input or not profile.features:
            confidence: ConfidenceLevel = "low"
        elif analysis is not None and (emb_score is not None or row_is_ai or len(src_tokens) >= 25):
            confidence = "high"
        else:
            confidence = "medium"

        drafts.append(
            ComputedComparisonDraft(
                source=src,
                rank_order=1,  # Assigned after sorting
                overall_similarity_score=overall_score,
                model_estimate_percent=sim_pct,
                similarity_band=band,
                comparison_method=row_method,
                provider_used=row_provider,
                confidence_indicator=confidence,
                feature_similarity_score=feature_similarity_score,
                problem_solution_score=ps_res.score,
                keyword_concept_score=keyword_concept_score,
                findings=findings_text,
                feature_comparisons=feature_items,
                differing_features=differing_features[:8],
                overlapping_concepts=overlapping_concepts,
                further_investigation=further_investigation[:6],
                evidence_excerpts=verified_excerpts[:4],
                evidence_references=evidence_refs,
                is_ai_generated=row_is_ai,
            )
        )

    # Sort descending by overall_similarity_score and assign final rank_order
    drafts.sort(key=lambda d: (-d.overall_similarity_score, str(d.source.source_id)))
    ranked_drafts: list[ComputedComparisonDraft] = []
    for idx, item in enumerate(drafts, start=1):
        ranked_drafts.append(
            ComputedComparisonDraft(
                source=item.source,
                rank_order=idx,
                overall_similarity_score=item.overall_similarity_score,
                model_estimate_percent=item.model_estimate_percent,
                similarity_band=item.similarity_band,
                comparison_method=item.comparison_method,
                provider_used=item.provider_used,
                confidence_indicator=item.confidence_indicator,
                feature_similarity_score=item.feature_similarity_score,
                problem_solution_score=item.problem_solution_score,
                keyword_concept_score=item.keyword_concept_score,
                findings=item.findings,
                feature_comparisons=item.feature_comparisons,
                differing_features=item.differing_features,
                overlapping_concepts=item.overlapping_concepts,
                further_investigation=item.further_investigation,
                evidence_excerpts=item.evidence_excerpts,
                evidence_references=item.evidence_references,
                is_ai_generated=item.is_ai_generated,
            )
        )

    agg_method = ranked_drafts[0].comparison_method if ranked_drafts else "tfidf_cosine"
    agg_provider = gemini_provider_tag or (
        f"tfidf+{emb_provider_used}" if emb_provider_used else "deterministic_tfidf"
    )
    return ComparisonEngineOutput(
        profile=profile,
        comparisons=ranked_drafts,
        comparison_method=agg_method,
        provider_used=agg_provider,
        is_fallback=emb_fallback,
        warnings=list(dict.fromkeys(warnings)),
    )
