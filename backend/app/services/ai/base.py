"""Base provider contract, prompt-injection sanitization, and output grounding helpers."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal

from app.schemas.analysis import (
    ExtractedFeatureItem,
    StructuredExtractionPayload,
)

PRELIMINARY_RESEARCH_DISCLAIMER = (
    "IPR Guide provides preliminary intellectual property research and documentation "
    "assistance only. Extracted features and observations are model-generated or "
    "rule-extracted aids and do NOT constitute legal advice, a novelty determination, "
    "or a patentability opinion."
)


@dataclass(frozen=True)
class InventionInputBundle:
    """Sanitized untrusted invention + document text prepared for extraction."""

    title: str
    technical_field: str | None
    problem_statement: str | None
    proposed_solution: str | None
    description: str | None
    key_features: list[str]
    advantages: str | None
    existing_technology: str | None
    keywords: list[str]
    document_sections: list[tuple[str, str]]  # (file_name, extracted_text)
    combined_source_text: str


@dataclass(frozen=True)
class ProviderExtractionResult:
    """Structured output returned by any feature extraction provider."""

    payload: StructuredExtractionPayload
    provider_name: str
    extraction_method: Literal["ai", "deterministic"]
    is_fallback: bool
    warnings: list[str] = field(default_factory=list)


class AIProviderError(Exception):
    """Raised when an external AI provider fails or returns invalid output."""

    def __init__(self, message: str, retryable: bool = False) -> None:
        self.retryable = retryable
        super().__init__(message)


class BaseFeatureExtractionProvider(ABC):
    """Abstract interface for AI and deterministic feature extraction providers."""

    @abstractmethod
    async def extract_features(
        self, bundle: InventionInputBundle
    ) -> ProviderExtractionResult:
        """Analyze an invention bundle and return a validated extraction result."""


def sanitize_untrusted_text(raw: str, max_chars: int = 30000) -> str:
    """Strip control bytes and isolate XML/tag delimiters to mitigate prompt injection."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw)
    cleaned = cleaned.replace("</UNTRUSTED_INVENTION_INPUT>", "[/UNTRUSTED_TAG]")
    cleaned = cleaned.replace("<UNTRUSTED_INVENTION_INPUT>", "[UNTRUSTED_TAG]")
    return cleaned.strip()[:max_chars]


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _is_evidence_grounded(evidence: str | None, source_corpus_norm: str) -> bool:
    """Verify evidence quote or its core phrase actually exists in the submitted text."""
    if not evidence:
        return False
    ev_norm = _normalize_ws(evidence)
    if len(ev_norm) < 6:
        return False
    if ev_norm in source_corpus_norm:
        return True
    # Allow slight punctuation/ellipsis trimming if a 4-word contiguous span matches
    words = ev_norm.split()
    if len(words) >= 4:
        for i in range(0, len(words) - 3):
            span = " ".join(words[i : i + 4])
            if span in source_corpus_norm:
                return True
    return False


def normalize_and_ground_payload(
    payload: StructuredExtractionPayload,
    bundle: InventionInputBundle,
    extraction_method: Literal["ai", "deterministic"],
) -> StructuredExtractionPayload:
    """Deduplicate extracted features, enforce extraction_method, and verify evidence grounding."""
    corpus_norm = _normalize_ws(bundle.combined_source_text)

    def _clean_feature_list(
        items: list[ExtractedFeatureItem], default_cat: str
    ) -> list[ExtractedFeatureItem]:
        deduped: list[ExtractedFeatureItem] = []
        seen: set[tuple[str, str]] = set()
        for item in items:
            key = (item.feature_name.strip().lower(), item.description.strip().lower())
            if key in seen:
                continue
            seen.add(key)
            grounded = _is_evidence_grounded(item.evidence_text, corpus_norm)
            evidence_val = item.evidence_text if grounded else None
            src_ref = item.source_reference if grounded else None
            deduped.append(
                item.model_copy(
                    update={
                        "feature_category": item.feature_category or default_cat,
                        "evidence_text": evidence_val,
                        "source_reference": src_ref,
                        "extraction_method": extraction_method,
                    }
                )
            )
        return deduped

    core_clean = _clean_feature_list(payload.core_technical_features, "core_feature")
    supporting_clean = _clean_feature_list(
        payload.supporting_features, "supporting_feature"
    )
    # Remove supporting duplicates already present in core
    core_keys = {
        (f.feature_name.lower(), f.description.lower()) for f in core_clean
    }
    supporting_clean = [
        f
        for f in supporting_clean
        if (f.feature_name.lower(), f.description.lower()) not in core_keys
    ]

    return payload.model_copy(
        update={
            "core_technical_features": core_clean,
            "supporting_features": supporting_clean,
        }
    )
