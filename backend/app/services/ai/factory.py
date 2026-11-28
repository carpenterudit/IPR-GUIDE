"""AI provider selection and explicit fallback orchestration."""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings
from app.services.ai.base import (
    AIProviderError,
    InventionInputBundle,
    ProviderExtractionResult,
)
from app.services.ai.deterministic_provider import DeterministicFeatureExtractionProvider
from app.services.ai.gemini_provider import GeminiFeatureExtractionProvider

logger = logging.getLogger(__name__)


async def run_extraction_with_provider(
    bundle: InventionInputBundle,
    settings: Settings | None = None,
) -> ProviderExtractionResult:
    """Execute configured AI provider, falling back explicitly when unavailable."""
    cfg = settings or get_settings()

    if cfg.llm_provider == "mock":
        provider = DeterministicFeatureExtractionProvider(
            fallback_reason="LLM_PROVIDER is configured as mock"
        )
        return await provider.extract_features(bundle)

    if cfg.llm_provider == "gemini":
        if not cfg.gemini_api_key.strip():
            if not cfg.ai_allow_fallback:
                raise AIProviderError("GEMINI_API_KEY is not configured.", retryable=False)
            logger.warning("GEMINI_API_KEY missing; using deterministic fallback extractor.")
            fallback = DeterministicFeatureExtractionProvider(
                fallback_reason="GEMINI_API_KEY is not configured"
            )
            return await fallback.extract_features(bundle)

        gemini = GeminiFeatureExtractionProvider(settings=cfg)
        try:
            return await gemini.extract_features(bundle)
        except AIProviderError as exc:
            if not cfg.ai_allow_fallback:
                raise
            logger.warning(
                "Gemini extraction failed (%s); falling back to deterministic extractor.",
                exc,
            )
            fallback = DeterministicFeatureExtractionProvider(fallback_reason=str(exc))
            return await fallback.extract_features(bundle)

    raise AIProviderError(f"Unsupported LLM provider: {cfg.llm_provider}", retryable=False)
