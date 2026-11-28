import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as analysisApi from "../api/analysisApi";
import * as comparisonApi from "../api/comparisonApi";
import * as discoveryApi from "../api/discoveryApi";
import { AnalysisSection } from "../components/AnalysisSection";
import { ComparisonSection } from "../components/ComparisonSection";
import { DiscoverySection } from "../components/DiscoverySection";
import {
  makeAxiosError,
  mockAnalysisCompleted,
  mockComparisonDetail,
  mockComparisonItem,
  mockGapItem,
  mockInventionDraft,
  mockRecommendationItem,
  mockSearchRunCompleted,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("AI Feature Analysis, Prior-Art Discovery & Comparison (M4–M6)", () => {
  it("runs AI feature analysis, handles loading/error states, and renders deterministic fallback & evidence", async () => {
    vi.spyOn(analysisApi, "listInventionAnalyses").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      items: [],
      total: 0,
    });

    const fallbackAnalysis = {
      ...mockAnalysisCompleted,
      extraction_method: "deterministic" as const,
      is_fallback: true,
      llm_provider_used: "rule-based",
      duplicate_reused: true,
      extracted_features: [
        {
          ...mockAnalysisCompleted.extracted_features[0],
          extraction_method: "deterministic" as const,
        },
      ],
    };

    const analyzeSpy = vi
      .spyOn(analysisApi, "analyzeInvention")
      .mockRejectedValueOnce(makeAxiosError(503, "AI_UNAVAILABLE", "Gemini quota exceeded."))
      .mockResolvedValueOnce(fallbackAnalysis);
    vi.spyOn(analysisApi, "getAnalysisDetail").mockResolvedValue(fallbackAnalysis);

    const { user } = renderWithProviders(
      <AnalysisSection inventionId={mockInventionDraft.invention_id} />
    );

    expect(await screen.findByText(/No feature extraction run yet/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Analyze Invention" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Gemini quota exceeded.");

    await user.click(screen.getByRole("button", { name: "Analyze Invention" }));
    await waitFor(() => expect(analyzeSpy).toHaveBeenCalledTimes(2));

    expect(await screen.findByText(/Deterministic Fallback/i)).toBeInTheDocument();
    expect(screen.getByText(/Confidence: 91%/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Hardware controller sampling PV array current at 1 kHz/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Reused matching completed analysis for unchanged invention/i)
    ).toBeInTheDocument();
  });

  it("executes Prior-Art Discovery, displays provider warnings, safe links, and empty states", async () => {
    vi.spyOn(discoveryApi, "listInventionSearchRuns").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      items: [],
      total: 0,
    });
    const discoverSpy = vi
      .spyOn(discoveryApi, "discoverPriorArt")
      .mockRejectedValueOnce(makeAxiosError(500, "DISCOVERY_FAILED", "Discovery backend error."))
      .mockResolvedValueOnce(mockSearchRunCompleted)
      .mockResolvedValueOnce({
        ...mockSearchRunCompleted,
        search_run_id: "sr-empty",
        total_sources_found: 0,
        warnings: [],
        results: [],
      });
    vi.spyOn(discoveryApi, "getSearchRunDetail")
      .mockResolvedValueOnce(mockSearchRunCompleted)
      .mockResolvedValueOnce({
        ...mockSearchRunCompleted,
        search_run_id: "sr-empty",
        total_sources_found: 0,
        warnings: [],
        results: [],
      });

    const { user } = renderWithProviders(
      <DiscoverySection inventionId={mockInventionDraft.invention_id} />
    );

    expect(await screen.findByText(/No prior-art discovery runs yet/i)).toBeInTheDocument();

    // Error state
    await user.click(screen.getByRole("button", { name: "Discover Prior Art" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Discovery backend error.");

    // Toggle off Crossref and succeed with populated result + warning banner
    await user.click(screen.getByLabelText("Crossref"));
    await user.click(screen.getByRole("button", { name: "Discover Prior Art" }));
    await waitFor(() => expect(discoverSpy).toHaveBeenCalledTimes(2));

    expect(
      await screen.findByText("Hybrid Variable-Step MPPT Under Partial Shading")
    ).toBeInTheDocument();
    expect(screen.getByText(/Partial Provider Warnings/i)).toBeInTheDocument();
    expect(screen.getByText(/Relevance Estimate: 84% \(High\)/i)).toBeInTheDocument();

    const extLink = screen.getByRole("link", { name: /View Original Source/i });
    expect(extLink).toHaveAttribute("href", "https://openalex.org/W12345");
    expect(extLink).toHaveAttribute("rel", "noopener noreferrer");

    // Empty discovery result
    await user.click(screen.getByRole("button", { name: "Discover Prior Art" }));
    expect(
      await screen.findByText(/No matching publications were returned by the selected providers/i)
    ).toBeInTheDocument();
  });

  it("displays algorithmic similarity estimate disclaimer, feature overlap, technical gaps, and recommendations", async () => {
    vi.spyOn(comparisonApi, "listInventionComparisons").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 1,
      latest_comparison_method: "tfidf_cosine",
      score_disclaimer: "Model Estimate — NOT a legal determination.",
      items: [mockComparisonItem],
    });
    vi.spyOn(comparisonApi, "getComparisonDetail").mockResolvedValue(mockComparisonDetail);
    vi.spyOn(comparisonApi, "listInventionGaps").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 1,
      high_count: 1,
      medium_count: 0,
      low_count: 0,
      legal_disclaimer: "Preliminary only.",
      items: [mockGapItem],
    });
    vi.spyOn(comparisonApi, "listInventionRecommendations").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 1,
      legal_disclaimer: "Preliminary only.",
      items: [mockRecommendationItem],
    });
    const compareSpy = vi
      .spyOn(comparisonApi, "compareInvention")
      .mockRejectedValueOnce(makeAxiosError(400, "MISSING_SOURCES", "Run discovery first."));

    const { user } = renderWithProviders(
      <ComparisonSection inventionId={mockInventionDraft.invention_id} />
    );

    expect(await screen.findByText("Top Model Estimate")).toBeInTheDocument();
    expect(screen.getByText(/Algorithmic Research Estimate Only:/i)).toBeInTheDocument();
    expect(screen.getByText(/NOT a legal novelty percentage/i)).toBeInTheDocument();
    expect(screen.getByText("72%")).toBeInTheDocument();

    // Feature comparison & differing aspects
    expect(await screen.findByText("Side-by-Side Comparison: Rank #1")).toBeInTheDocument();
    expect(screen.getByText("Similar Terms")).toBeInTheDocument();
    expect(
      screen.getByText(/Dual Hall current sensor telemetry not evidenced in source abstract/i)
    ).toBeInTheDocument();

    // Gaps & recommendations
    expect(screen.getByText("Missing Switching Frequency Ranges")).toBeInTheDocument();
    expect(screen.getByText("What gate drive frequency range is targeted?")).toBeInTheDocument();
    expect(screen.getByText("Document PWM Carrier Frequency Range")).toBeInTheDocument();

    // Re-running handles API error cleanly
    await user.click(screen.getByRole("button", { name: "Run Comparison & Gap Check" }));
    await waitFor(() => expect(compareSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole("alert")).toHaveTextContent("Run discovery first.");
  });
});
