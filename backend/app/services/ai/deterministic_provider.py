"""Deterministic rule-based NLP fallback extractor (zero API keys, always clearly labelled)."""

from __future__ import annotations

import re
from collections import Counter

from app.schemas.analysis import (
    ComponentFunctionItem,
    ComponentRelationshipItem,
    ExtractedFeatureItem,
    StructuredExtractionPayload,
)
from app.services.ai.base import (
    BaseFeatureExtractionProvider,
    InventionInputBundle,
    ProviderExtractionResult,
    normalize_and_ground_payload,
)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using", "based",
    "system", "method", "device", "invention", "present", "proposed", "provides",
    "which", "wherein", "comprising", "have", "has", "are", "was", "were", "can",
    "will", "also", "such", "their", "there", "these", "those", "more", "than",
    "over", "under", "between", "through", "about", "while", "when", "used", "use",
    "data", "user", "users", "high", "low", "new", "one", "two", "document", "title",
}

_COMPONENT_HINTS = (
    "sensor", "controller", "microcontroller", "module", "unit", "processor",
    "algorithm", "model", "network", "gateway", "server", "battery", "panel",
    "membrane", "filter", "probe", "interface", "actuator", "engine", "detector",
    "classifier", "database", "circuit", "antenna", "valve", "motor",
)


def _split_sentences(text: str) -> list[str]:
    raw_sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [s.strip() for s in raw_sentences if len(s.strip()) >= 15]


def _extract_keywords(text: str, explicit_keywords: list[str], limit: int = 10) -> list[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", text.lower())
    counts = Counter(tok for tok in tokens if tok not in _STOPWORDS and not tok.isdigit())
    result: list[str] = []
    seen: set[str] = set()
    for kw in explicit_keywords:
        cleaned = kw.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    for tok, _ in counts.most_common(limit * 2):
        if tok not in seen:
            seen.add(tok)
            result.append(tok)
        if len(result) >= limit:
            break
    return result


class DeterministicFeatureExtractionProvider(BaseFeatureExtractionProvider):
    """Deterministic fallback extractor using heuristic NLP over submitted fields & docs."""

    def __init__(self, fallback_reason: str | None = None) -> None:
        self.fallback_reason = fallback_reason

    async def extract_features(
        self, bundle: InventionInputBundle
    ) -> ProviderExtractionResult:
        corpus = bundle.combined_source_text
        sentences = _split_sentences(corpus)

        # Build neutral summary from first 2 informative sentences
        summary_parts = [
            s for s in sentences if not s.lower().startswith("title:")
        ][:2]
        summary = (
            " ".join(summary_parts)[:600]
            if summary_parts
            else f"Preliminary technical summary for '{bundle.title}'."
        )

        technical_problem = (
            bundle.problem_statement
            or next(
                (s for s in sentences if any(w in s.lower() for w in ("problem", "challenge", "limitation", "issue", "waste", "inefficient"))),
                "Not explicitly stated in submission.",
            )
        )
        proposed_solution = (
            bundle.proposed_solution
            or next(
                (s for s in sentences if any(w in s.lower() for w in ("propose", "solve", "architecture", "system", "module", "probe", "method"))),
                bundle.description[:500] if bundle.description else "Not explicitly stated in submission.",
            )
        )

        # Core technical features from explicit key_features or top sentences
        core_features: list[ExtractedFeatureItem] = []
        for idx, feat in enumerate(bundle.key_features[:8], start=1):
            core_features.append(
                ExtractedFeatureItem(
                    feature_name=feat[:120],
                    description=feat,
                    feature_category="core_feature",
                    evidence_text=feat,
                    source_reference="Invention Form (Key Features)",
                    confidence_score=0.80,
                    extraction_method="deterministic",
                    importance="high" if idx <= 3 else "medium",
                )
            )

        if not core_features:
            for idx, sent in enumerate(sentences[:5], start=1):
                short_name = " ".join(sent.split()[:6]).rstrip(".,;:")
                core_features.append(
                    ExtractedFeatureItem(
                        feature_name=short_name[:120] or f"Extracted Feature {idx}",
                        description=sent[:500],
                        feature_category="core_feature",
                        evidence_text=sent[:400],
                        source_reference=(
                            f"Document: {bundle.document_sections[0][0]}"
                            if bundle.document_sections and sent in bundle.document_sections[0][1]
                            else "Invention Submission"
                        ),
                        confidence_score=0.68,
                        extraction_method="deterministic",
                        importance="high" if idx <= 2 else "medium",
                    )
                )

        # Supporting features from advantages or additional document sentences
        supporting_features: list[ExtractedFeatureItem] = []
        if bundle.advantages:
            adv_sentences = _split_sentences(bundle.advantages) or [bundle.advantages]
            for adv in adv_sentences[:3]:
                supporting_features.append(
                    ExtractedFeatureItem(
                        feature_name=" ".join(adv.split()[:6]).rstrip(".,;:")[:120] or "Technical Advantage",
                        description=adv[:500],
                        feature_category="advantage",
                        evidence_text=adv[:400],
                        source_reference="Invention Form (Advantages)",
                        confidence_score=0.72,
                        extraction_method="deterministic",
                        importance="medium",
                    )
                )

        for filename, doc_text in bundle.document_sections:
            for doc_sent in _split_sentences(doc_text)[:3]:
                supporting_features.append(
                    ExtractedFeatureItem(
                        feature_name=" ".join(doc_sent.split()[:6]).rstrip(".,;:")[:120] or "Document Feature",
                        description=doc_sent[:500],
                        feature_category="supporting_feature",
                        evidence_text=doc_sent[:400],
                        source_reference=f"Document: {filename}",
                        confidence_score=0.65,
                        extraction_method="deterministic",
                        importance="medium",
                    )
                )

        # Components & functions
        components: list[ComponentFunctionItem] = []
        seen_comps: set[str] = set()
        for sent in sentences:
            lower = sent.lower()
            for hint in _COMPONENT_HINTS:
                if re.search(rf"\b{hint}s?\b", lower) and hint not in seen_comps:
                    seen_comps.add(hint)
                    components.append(
                        ComponentFunctionItem(
                            component_name=hint.title(),
                            function=sent[:300],
                            source_reference="Extracted from submission text",
                        )
                    )
                if len(components) >= 6:
                    break
            if len(components) >= 6:
                break

        relationships: list[ComponentRelationshipItem] = []
        if len(components) >= 2:
            for idx in range(len(components) - 1):
                relationships.append(
                    ComponentRelationshipItem(
                        source_component=components[idx].component_name,
                        target_component=components[idx + 1].component_name,
                        relationship="Co-operates within the described system workflow (heuristic detection).",
                    )
                )

        advantages_list = (
            _split_sentences(bundle.advantages) if bundle.advantages else []
        )
        keywords = _extract_keywords(corpus, bundle.keywords)
        applications = [
            f"{bundle.technical_field} deployments"
            if bundle.technical_field
            else "Domain-specific technical implementations"
        ]

        # Identify missing or unclear technical details
        missing_info: list[str] = []
        if not bundle.problem_statement:
            missing_info.append("Problem statement is not explicitly separated from general notes.")
        if not bundle.proposed_solution and not bundle.description:
            missing_info.append("Detailed technical architecture or working steps are missing.")
        if not bundle.advantages:
            missing_info.append("Quantifiable technical advantages over prior art are not specified.")
        if not bundle.existing_technology:
            missing_info.append("Existing background technology / prior art context is missing.")
        if len(components) < 2:
            missing_info.append("Individual hardware/software components and their interactions need clearer specification.")
        if not re.search(r"\d+", corpus):
            missing_info.append("Quantitative operating parameters (thresholds, accuracy, latency, ranges) are not specified.")

        working_mechanism = (
            bundle.description[:800]
            if bundle.description
            else proposed_solution
        )

        payload = StructuredExtractionPayload(
            invention_title=bundle.title,
            technical_field=bundle.technical_field or "General Technology",
            summary=summary,
            technical_problem=technical_problem,
            proposed_solution=proposed_solution,
            core_technical_features=core_features,
            supporting_features=supporting_features,
            components_and_functions=components,
            working_mechanism=working_mechanism,
            technical_advantages=advantages_list,
            technical_keywords=keywords,
            possible_applications=applications,
            component_relationships=relationships,
            missing_or_unclear_info=missing_info,
        )
        grounded = normalize_and_ground_payload(
            payload, bundle=bundle, extraction_method="deterministic"
        )

        warning_msg = (
            f"Deterministic fallback extractor was used instead of Gemini AI ({self.fallback_reason})."
            if self.fallback_reason
            else "Deterministic fallback extractor was used (LLM_PROVIDER=mock)."
        )

        return ProviderExtractionResult(
            payload=grounded,
            provider_name="deterministic_fallback",
            extraction_method="deterministic",
            is_fallback=True,
            warnings=[warning_msg],
        )
