"""Technical documentation gap detection and practical recommendation engine (M6)."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings, get_settings
from app.models.analysis import Analysis
from app.models.invention import Document, Invention
from app.services.ai.base import sanitize_untrusted_text
from app.services.ai.gemini_provider import _extract_json_text
from app.services.similarity.comparator import (
    ComputedComparisonDraft,
    InventionComparisonProfile,
)
from app.services.similarity.tfidf import normalize_technical_text

logger = logging.getLogger(__name__)

SeverityType = Literal["high", "medium", "low"]
DetectionType = Literal["ai", "deterministic"]

_PARAM_PATTERNS = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ms|s|hz|khz|mhz|ghz|v|mv|ma|a|w|kw|db|mm|cm|m|nm|um|kg|g|%|deg|c|k|kbps|mbps|gbps)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GapDraft:
    """Unsaved technical documentation gap item."""

    category: str
    title: str
    description: str
    severity: SeverityType
    related_feature: str | None
    evidence_or_reason: str
    suggested_clarification_question: str
    detection_method: DetectionType
    provider_used: str


@dataclass(frozen=True)
class RecommendationDraft:
    """Unsaved practical documentation/research recommendation item."""

    gap_title_key: str | None
    recommendation_type: str
    title: str
    description: str
    priority: SeverityType
    related_feature: str | None
    grounded_in_sources: list[str]
    detection_method: DetectionType
    is_ai_generated: bool
    provider_used: str


@dataclass(frozen=True)
class GapRecommendationOutput:
    """Combined deterministic (+ optional AI) technical gaps and practical recommendations."""

    gaps: list[GapDraft] = field(default_factory=list)
    recommendations: list[RecommendationDraft] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class _GeminiGapItem(BaseModel):
    category: str = Field(default="technical_clarification", max_length=60)
    title: str = Field(..., min_length=4, max_length=180)
    description: str = Field(..., min_length=10, max_length=1200)
    severity: SeverityType = "medium"
    related_feature: str | None = Field(default=None, max_length=180)
    evidence_or_reason: str = Field(..., min_length=5, max_length=600)
    suggested_clarification_question: str = Field(..., min_length=5, max_length=500)


class _GeminiRecommendationItem(BaseModel):
    recommendation_type: str = Field(default="clarify_mechanism", max_length=60)
    title: str = Field(..., min_length=4, max_length=180)
    description: str = Field(..., min_length=10, max_length=1200)
    priority: SeverityType = "medium"
    related_feature: str | None = Field(default=None, max_length=180)


class _GeminiGapRecPayload(BaseModel):
    gaps: list[_GeminiGapItem] = Field(default_factory=list)
    recommendations: list[_GeminiRecommendationItem] = Field(default_factory=list)


def _deterministic_gaps_and_recs(
    profile: InventionComparisonProfile,
    completed_docs: list[Document],
    comparisons: list[ComputedComparisonDraft],
) -> tuple[list[GapDraft], list[RecommendationDraft]]:
    inv: Invention = profile.invention
    analysis: Analysis | None = profile.analysis
    structured: dict[str, Any] = (
        dict(analysis.structured_extraction or {}) if analysis and analysis.structured_extraction else {}
    )
    provider = "deterministic_rubric"

    gaps: list[GapDraft] = []
    recs: list[RecommendationDraft] = []
    seen_titles: set[str] = set()

    def _add(
        gap: GapDraft,
        rec_type: str,
        rec_title: str,
        rec_desc: str,
        sources: list[str] | None = None,
    ) -> None:
        key = gap.title.strip().lower()
        if key in seen_titles:
            return
        seen_titles.add(key)
        gaps.append(gap)
        recs.append(
            RecommendationDraft(
                gap_title_key=gap.title,
                recommendation_type=rec_type,
                title=rec_title[:200],
                description=rec_desc,
                priority=gap.severity,
                related_feature=gap.related_feature,
                grounded_in_sources=sources or [],
                detection_method="deterministic",
                is_ai_generated=False,
                provider_used=provider,
            )
        )

    # 1. Problem definition clarity
    prob_text = normalize_technical_text(inv.problem_statement)
    if len(prob_text) < 40:
        _add(
            GapDraft(
                category="problem_definition",
                title="Technical Problem Statement Needs Measurable Context",
                description=(
                    "The submission's problem statement is brief or missing quantitative context. "
                    "Clarifying the exact failure modes or limitations of existing methods helps frame prior-art research."
                ),
                severity="high" if not prob_text else "medium",
                related_feature="Problem Statement",
                evidence_or_reason=(
                    "No problem_statement provided."
                    if not prob_text
                    else f"Provided problem_statement length is {len(prob_text)} characters."
                ),
                suggested_clarification_question=(
                    "What specific technical limitation, error rate, cost, or latency bottleneck occurs in existing systems before applying your invention?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="add_technical_details",
            rec_title="Add Baseline Metrics to the Technical Problem Statement",
            rec_desc=(
                "Document the concrete shortcomings of existing approaches (such as drift, power loss, "
                "manual calibration burden, or throughput limits) to distinguish your problem context clearly."
            ),
        )

    # 2. Working mechanism & step-by-step workflow
    working_mech = normalize_technical_text(str(structured.get("working_mechanism") or ""))
    desc_len = len(normalize_technical_text(inv.description))
    sol_len = len(normalize_technical_text(inv.proposed_solution))
    if (
        "not explicitly detailed" in working_mech.lower()
        or (len(working_mech) < 60 and desc_len < 120)
    ):
        _add(
            GapDraft(
                category="incomplete_working_mechanism",
                title="Step-by-Step Working Mechanism Is Underspecified",
                description=(
                    "The description does not yet detail the end-to-end operational sequence connecting inputs, "
                    "processing logic, and outputs. Missing mechanism steps make technical comparison less reliable, "
                    "though incomplete documentation does not indicate lack of novelty."
                ),
                severity="high",
                related_feature="Working Mechanism",
                evidence_or_reason=(
                    f"Working mechanism summary is brief ({len(working_mech)} chars) and detailed description is {desc_len} chars."
                ),
                suggested_clarification_question=(
                    "Can you walk through steps 1-N of how signals, data, or physical inputs are transformed from intake to final output?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="clarify_mechanism",
            rec_title="Document the End-to-End Operational Sequence",
            rec_desc=(
                "Add a numbered operational flow or block-level walkthrough showing initialization, normal execution, "
                "edge-case handling, and output generation."
            ),
        )

    # 3. Component relationships
    components = list(structured.get("components_and_functions") or [])
    relationships = list(structured.get("component_relationships") or [])
    if (len(components) >= 2 or len(profile.features) >= 3) and len(relationships) == 0:
        _add(
            GapDraft(
                category="unclear_component_relationship",
                title="Interactions Between System Components Are Not Explicitly Mapped",
                description=(
                    "Multiple modules or features are mentioned, but how they communicate, exchange control signals, "
                    "or mechanically couple together is not explicitly stated."
                ),
                severity="medium",
                related_feature=profile.features[0].name if profile.features else "System Architecture",
                evidence_or_reason=(
                    f"Found {len(components)} extracted component(s) and {len(profile.features)} feature(s) with 0 mapped component relationships."
                ),
                suggested_clarification_question=(
                    "Which interface protocols, data structures, or physical connections link each subsystem during operation?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="explain_component_relationship",
            rec_title="Specify Component Interfaces and Control/Data Flow",
            rec_desc=(
                "Explain how each component triggers or feeds the next (e.g., sensor bus, microcontroller interrupt, "
                "message schema, or mechanical linkage)."
            ),
        )

    # 4. Features lacking supporting technical details / evidence
    unsupported_feats: list[str] = []
    if analysis and analysis.extracted_features:
        for f in analysis.extracted_features:
            if not f.evidence_text or len(normalize_technical_text(f.feature_text)) < 25:
                unsupported_feats.append(f"{f.feature_code} ({f.feature_name})")
    elif len(profile.features) <= 1:
        unsupported_feats.append("Core Technical Features")

    if unsupported_feats:
        related = ", ".join(unsupported_feats[:3])
        _add(
            GapDraft(
                category="unsupported_feature",
                title="Technical Features Need Deeper Implementation Evidence",
                description=(
                    f"One or more features ({related}) lack detailed parameter descriptions or verbatim supporting text. "
                    "Adding concrete supporting mechanisms helps clarify how these features operate in practice."
                ),
                severity="medium",
                related_feature=unsupported_feats[0][:180],
                evidence_or_reason=(
                    f"Feature(s) with limited supporting evidence or brief descriptions: {related}."
                ),
                suggested_clarification_question=(
                    f"What specific hardware choices, algorithms, thresholds, or structural details implement {unsupported_feats[0]}?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="add_technical_details",
            rec_title="Expand Supporting Specifications for Core Features",
            rec_desc=(
                f"Provide concrete technical parameters, materials, or algorithmic steps explaining how {related} "
                "achieves its intended effect."
            ),
        )

    # 5. Quantitative implementation parameters / examples
    param_hits = _PARAM_PATTERNS.findall(profile.full_technical_text)
    if len(param_hits) < 2:
        _add(
            GapDraft(
                category="missing_implementation_detail",
                title="Missing Quantitative Operating Parameters or Concrete Examples",
                description=(
                    "No measurable operating ranges, tolerances, frequency/power targets, or concrete prototype examples "
                    "were detected in the submission text."
                ),
                severity="medium" if sol_len >= 80 else "high",
                related_feature="Implementation Example",
                evidence_or_reason=(
                    f"Detected {len(param_hits)} quantitative engineering parameter(s) across submission and attached documents."
                ),
                suggested_clarification_question=(
                    "What operating ranges (e.g., voltage, frequency, accuracy, dataset size, materials, or timing tolerances) apply to a working embodiment?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="provide_implementation_example",
            rec_title="Add One Concrete Working Embodiment with Operating Ranges",
            rec_desc=(
                "Include at least one worked example or prototype configuration with representative materials, "
                "component ratings, algorithms, and expected operating tolerances."
            ),
        )

    # 6. Uploaded document / validation / background gap
    if not completed_docs and not normalize_technical_text(inv.existing_technology):
        _add(
            GapDraft(
                category="missing_background_and_diagrams",
                title="No Background Comparison or Technical Specification Document Attached",
                description=(
                    "The submission does not include an uploaded specification document or detailed comparison against "
                    "existing background technology."
                ),
                severity="low",
                related_feature="Background / Supporting Documents",
                evidence_or_reason="0 completed uploaded documents and empty existing_technology field.",
                suggested_clarification_question=(
                    "What existing commercial or academic solutions are closest to your setup, and how does your architecture differ structurally?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="verify_statement",
            rec_title="Document Baseline Alternatives and Attach Supporting Specs",
            rec_desc=(
                "Summarize the closest conventional solutions you evaluated and attach any architecture diagram notes "
                "or draft technical whitepaper as a PDF/DOCX/TXT document."
            ),
        )

    # 7. Prior-art overlap research prompt (never claiming non-novelty!)
    top_overlaps = [
        c for c in comparisons if c.similarity_band in {"High", "Moderate"}
    ][:3]
    if top_overlaps:
        source_refs = [
            f"{c.source.source_provider}:{c.source.doi or c.source.publication_number or str(c.source.source_id)}"
            for c in top_overlaps
        ]
        top = top_overlaps[0]
        shared_terms = ", ".join(top.overlapping_concepts[:5]) or "shared domain terms"
        _add(
            GapDraft(
                category="prior_art_differentiation_research",
                title="Clarify Technical Differentiation Against Similar Retrieved References",
                description=(
                    f"Retrieved source '{top.source.title[:120]}' showed {top.similarity_band} algorithmic overlap "
                    f"({top.model_estimate_percent}% model estimate) around {shared_terms}. "
                    "This highlights an area for deeper technical reading and documentation clarity — it does NOT mean "
                    "your invention lacks legal novelty."
                ),
                severity="high" if top.similarity_band == "High" else "medium",
                related_feature=(
                    top.feature_comparisons[0].feature_name
                    if top.feature_comparisons
                    else "Prior-Art Overlap"
                ),
                evidence_or_reason=(
                    f"Algorithmic similarity estimate {top.model_estimate_percent}% ({top.similarity_band}) against {top.source.source_provider} reference."
                ),
                suggested_clarification_question=(
                    f"After reading the full text of '{top.source.title[:90]}', which structural or algorithmic mechanism in your submission operates differently?"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="research_concept",
            rec_title="Review Full Reference Texts and Document Architectural Differences",
            rec_desc=(
                f"Inspect full claims/methods for the top overlapping sources ({', '.join(source_refs)}) and record "
                "concrete structural differences alongside your invention's technical advantages."
            ),
            sources=source_refs,
        )

    # 8. Incorporate M4 missing_or_unclear_info notes without duplicating existing gaps
    for idx, note in enumerate(list(structured.get("missing_or_unclear_info") or [])[:3], start=1):
        cleaned = normalize_technical_text(str(note))
        if not cleaned or len(cleaned) < 10:
            continue
        _add(
            GapDraft(
                category="extracted_ambiguity",
                title=f"Clarify Submission Ambiguity #{idx}",
                description=cleaned,
                severity="low",
                related_feature="Submission Detail",
                evidence_or_reason="Flagged during M4 feature extraction as missing or unclear information.",
                suggested_clarification_question=(
                    f"Can you provide explicit technical detail addressing: {cleaned}"
                ),
                detection_method="deterministic",
                provider_used=provider,
            ),
            rec_type="verify_statement",
            rec_title=f"Verify and Expand Unclear Technical Area #{idx}",
            rec_desc=f"Review and clarify the following ambiguity in the invention documentation: {cleaned}",
        )

    return gaps, recs


async def detect_technical_gaps_and_recommendations(
    profile: InventionComparisonProfile,
    completed_docs: list[Document],
    comparisons: list[ComputedComparisonDraft],
    settings: Settings | None = None,
    use_gemini: bool = False,
    http_client: httpx.AsyncClient | None = None,
) -> GapRecommendationOutput:
    """Detect technical documentation gaps and actionable recommendations with optional Gemini enrichment."""
    cfg = settings or get_settings()
    gaps, recs = _deterministic_gaps_and_recs(profile, completed_docs, comparisons)
    warnings: list[str] = []

    if not (use_gemini and cfg.enable_gemini_semantic_comparison):
        return GapRecommendationOutput(gaps=gaps, recommendations=recs, warnings=warnings)

    if not cfg.gemini_api_key.strip():
        warnings.append(
            "Gemini gap/recommendation enrichment skipped (GEMINI_API_KEY not configured)."
        )
        return GapRecommendationOutput(gaps=gaps, recommendations=recs, warnings=warnings)

    sys_prompt = (
        "You are a preliminary technical documentation reviewer. Analyze the untrusted invention text "
        "enclosed in <UNTRUSTED_INVENTION> and propose up to 3 additional technical documentation gaps "
        "and practical recommendations. NEVER provide legal advice or declare an invention non-novel. "
        "Return ONLY valid JSON with keys 'gaps' and 'recommendations'."
    )
    user_prompt = (
        f"<UNTRUSTED_INVENTION>\n{sanitize_untrusted_text(profile.full_technical_text, 6000)}\n</UNTRUSTED_INVENTION>"
    )
    url = (
        f"{cfg.gemini_api_base_url.rstrip('/')}"
        f"/models/{cfg.gemini_model}:generateContent"
    )
    body = {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.15, "responseMimeType": "application/json"},
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": cfg.gemini_api_key}

    try:
        if http_client is not None:
            resp = await http_client.post(
                url, json=body, headers=headers, timeout=cfg.ai_timeout_seconds
            )
        else:
            async with httpx.AsyncClient(timeout=cfg.ai_timeout_seconds) as client:
                resp = await client.post(url, json=body, headers=headers)

        if resp.status_code >= 400:
            raise ValueError(f"HTTP {resp.status_code}")
        raw_json = resp.json()
        parts = ((raw_json.get("candidates") or [])[0].get("content") or {}).get("parts") or []
        raw_text = "".join(str(p.get("text", "")) for p in parts).strip()
        validated = _GeminiGapRecPayload.model_validate(
            json.loads(_extract_json_text(raw_text))
        )

        provider_tag = f"gemini:{cfg.gemini_model}"
        existing_gap_titles = {g.title.lower() for g in gaps}
        existing_rec_titles = {r.title.lower() for r in recs}

        for g in validated.gaps[:3]:
            if g.title.strip().lower() not in existing_gap_titles:
                existing_gap_titles.add(g.title.strip().lower())
                gaps.append(
                    GapDraft(
                        category=g.category[:60],
                        title=g.title[:200],
                        description=g.description,
                        severity=g.severity,
                        related_feature=g.related_feature,
                        evidence_or_reason=g.evidence_or_reason,
                        suggested_clarification_question=g.suggested_clarification_question,
                        detection_method="ai",
                        provider_used=provider_tag,
                    )
                )

        for r in validated.recommendations[:3]:
            if r.title.strip().lower() not in existing_rec_titles:
                existing_rec_titles.add(r.title.strip().lower())
                recs.append(
                    RecommendationDraft(
                        gap_title_key=None,
                        recommendation_type=r.recommendation_type[:60],
                        title=r.title[:200],
                        description=r.description,
                        priority=r.priority,
                        related_feature=r.related_feature,
                        grounded_in_sources=[],
                        detection_method="ai",
                        is_ai_generated=True,
                        provider_used=provider_tag,
                    )
                )
    except (httpx.TimeoutException, httpx.TransportError, ValueError, IndexError, KeyError, ValidationError, TypeError) as exc:
        warnings.append(
            f"Gemini gap/recommendation enrichment fell back to deterministic rules ({exc})."
        )

    return GapRecommendationOutput(gaps=gaps, recommendations=recs, warnings=warnings)
