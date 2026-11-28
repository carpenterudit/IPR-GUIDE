import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import * as analysisApi from "../api/analysisApi";
import { AnalysesPage } from "../pages/AnalysesPage";
import { UnifiedPipelineSection } from "../components/UnifiedPipelineSection";
import {
  makeAxiosError,
  mockPipelineCompletedStatus,
  mockPipelineFailedStatus,
  mockPipelineHistoryItems,
  mockPipelineProcessingStatus,
  mockPipelineRetryResponse,
  mockPipelineStartResponse,
  mockRegularUser,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("M9.1 Unified Analysis Pipeline & History Frontend Integration", () => {
  it("protects /analyses route and exposes Analyses link in Navbar for authenticated users", async () => {
    const unauth = renderWithProviders(<App />, {
      route: "/analyses",
      initialUser: null,
    });
    expect(
      await screen.findByRole("heading", { name: /Sign in to IPR Guide/i })
    ).toBeInTheDocument();
    unauth.unmount();

    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: mockPipelineHistoryItems,
      total: 2,
      limit: 10,
      offset: 0,
    });

    renderWithProviders(<App />, {
      route: "/analyses",
      initialUser: mockRegularUser,
    });

    expect(
      await screen.findByRole("heading", { name: /Analysis Runs & History/i })
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Analyses" })).toBeInTheDocument();
  });

  it("starts unified pipeline, recovers from temporary poll error, completes to 100%, invalidates modules, and stops polling", async () => {
    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    const startSpy = vi
      .spyOn(analysisApi, "startAnalysisPipeline")
      .mockResolvedValue(mockPipelineStartResponse);

    const statusSpy = vi
      .spyOn(analysisApi, "getAnalysisPipelineStatus")
      .mockResolvedValueOnce(mockPipelineProcessingStatus)
      .mockRejectedValueOnce(makeAxiosError(500, "INTERNAL_ERROR", "Temporary gateway hiccup"))
      .mockResolvedValue(mockPipelineCompletedStatus);

    const { user, queryClient } = renderWithProviders(
      <UnifiedPipelineSection inventionId="inv-1111-0001" pollIntervalMs={40} />,
      { initialUser: mockRegularUser }
    );

    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");

    expect(
      await screen.findByText(/No unified pipeline run has been executed/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Run Full Analysis Pipeline/i }));

    await waitFor(() =>
      expect(startSpy).toHaveBeenCalledWith({
        invention_id: "inv-1111-0001",
        generate_report: true,
        include_appendix_urls: true,
        force_rerun: false,
      })
    );

    // Wait through processing -> temporary error -> completed (100%)
    expect(await screen.findByText(/8 sources found/i)).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByText(/4 comparisons, 2 gaps/i)).toBeInTheDocument();
    expect(screen.getByText(/v2 · 11 pages/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: ["invention-analyses", "inv-1111-0001"],
      });
      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: ["invention-reports", "inv-1111-0001"],
      });
      expect(invalidateSpy).toHaveBeenCalledWith({
        queryKey: ["invention-comparisons", "inv-1111-0001"],
      });
    });

    const callsAtTerminal = statusSpy.mock.calls.length;
    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(statusSpy.mock.calls.length).toBe(callsAtTerminal);
  });

  it("handles 409 active duplicate guard and surfaces completed_with_warnings + skipped report option", async () => {
    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.spyOn(analysisApi, "startAnalysisPipeline").mockRejectedValueOnce(
      makeAxiosError(
        409,
        "PIPELINE_ALREADY_ACTIVE",
        "An active analysis pipeline is already running.",
        { details: { active_analysis_id: "pipe-existing-1" } }
      )
    );
    vi.spyOn(analysisApi, "getAnalysisPipelineStatus").mockResolvedValue({
      ...mockPipelineCompletedStatus,
      analysis_id: "pipe-existing-1",
      status: "completed_with_warnings",
      generate_report: false,
      warnings: ["OpenAlex timed out; completed with fallback sources."],
      stage_results: {
        ...mockPipelineCompletedStatus.stage_results,
        generating_report: { status: "skipped", reason: "generate_report=false" },
      },
    });

    const { user } = renderWithProviders(
      <UnifiedPipelineSection inventionId="inv-1111-0001" pollIntervalMs={40} />,
      { initialUser: mockRegularUser }
    );

    await user.click(screen.getByLabelText(/Generate PDF report automatically/i));
    expect(screen.getByLabelText(/Include source URL appendix in PDF/i)).toBeDisabled();

    await user.click(screen.getByRole("button", { name: /Run Full Analysis Pipeline/i }));

    expect(
      await screen.findByText(/An active analysis pipeline is already running\./i)
    ).toBeInTheDocument();
    expect(await screen.findByText("Completed with Warnings")).toBeInTheDocument();
    expect(
      screen.getByText(/OpenAlex timed out; completed with fallback sources\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Skipped \(PDF generation disabled\)/i)).toBeInTheDocument();
  });

  it("displays failed state error, retries eligible failed pipeline, and handles 409 retry rejection cleanly", async () => {
    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: [mockPipelineHistoryItems[1]],
      total: 1,
      limit: 10,
      offset: 0,
    });
    vi.spyOn(analysisApi, "getAnalysisPipelineStatus")
      .mockResolvedValueOnce(mockPipelineFailedStatus)
      .mockResolvedValueOnce(mockPipelineProcessingStatus)
      .mockResolvedValue(mockPipelineCompletedStatus);

    const retrySpy = vi
      .spyOn(analysisApi, "retryAnalysisPipeline")
      .mockRejectedValueOnce(
        makeAxiosError(409, "RETRY_NOT_ELIGIBLE", "Pipeline is no longer in failed state.")
      )
      .mockResolvedValueOnce(mockPipelineRetryResponse);

    const { user } = renderWithProviders(
      <UnifiedPipelineSection inventionId="inv-1111-0001" pollIntervalMs={40} />,
      { initialUser: mockRegularUser }
    );

    expect(await screen.findByText("Pipeline execution failed")).toBeInTheDocument();

    // First click triggers 409 error gracefully
    await user.click(screen.getByRole("button", { name: /Retry Failed Pipeline/i }));
    expect(
      await screen.findByText(/Pipeline is no longer in failed state\./i)
    ).toBeInTheDocument();

    // Second click succeeds and resumes polling
    await user.click(screen.getByRole("button", { name: /Retry Failed Pipeline/i }));
    expect(retrySpy).toHaveBeenCalledTimes(2);
    expect(
      await screen.findByText(/Pipeline resumed from Discovering Prior Art \(2 stage\(s\) reused\)/i)
    ).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100")
    );
  });

  it("cancels active status polling cleanly on unmount", async () => {
    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: [
        {
          ...mockPipelineHistoryItems[0],
          analysis_id: "pipe-active-unmount",
          status: "processing",
          current_stage: "discovering_prior_art",
          progress_percent: 50,
        },
      ],
      total: 1,
      limit: 10,
      offset: 0,
    });
    const statusSpy = vi
      .spyOn(analysisApi, "getAnalysisPipelineStatus")
      .mockResolvedValue({
        ...mockPipelineProcessingStatus,
        analysis_id: "pipe-active-unmount",
      });

    const { unmount } = renderWithProviders(
      <UnifiedPipelineSection inventionId="inv-1111-0001" pollIntervalMs={40} />,
      { initialUser: mockRegularUser }
    );

    await waitFor(() =>
      expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "50")
    );
    const callsBeforeUnmount = statusSpy.mock.calls.length;
    unmount();

    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(statusSpy.mock.calls.length).toBe(callsBeforeUnmount);
  });

  it("supports AnalysesPage filtering, pagination, live progress inspection, and retry", async () => {
    const pagedFirst = Array.from({ length: 10 }, (_, idx) => ({
      ...mockPipelineHistoryItems[idx % 2],
      analysis_id: `pipe-page1-${idx}`,
      invention_title: `Invention Run ${idx + 1}`,
    }));

    const listSpy = vi
      .spyOn(analysisApi, "listAnalysisHistory")
      .mockResolvedValueOnce({
        items: pagedFirst,
        total: 12,
        limit: 10,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [mockPipelineHistoryItems[1]],
        total: 1,
        limit: 10,
        offset: 0,
      })
      .mockResolvedValue({
        items: [],
        total: 0,
        limit: 10,
        offset: 0,
      });

    vi.spyOn(analysisApi, "getAnalysisPipelineStatus").mockResolvedValue(
      mockPipelineFailedStatus
    );
    const retrySpy = vi
      .spyOn(analysisApi, "retryAnalysisPipeline")
      .mockResolvedValue(mockPipelineRetryResponse);

    const { user } = renderWithProviders(<AnalysesPage pollIntervalMs={40} />, {
      route: "/analyses",
      initialUser: mockRegularUser,
    });

    expect(await screen.findByText("Invention Run 1")).toBeInTheDocument();
    expect(screen.getByText(/Page 1 of 2 \(12 total runs\)/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Filter by pipeline status/i), {
      target: { value: "failed" },
    });

    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith({ status: "failed", limit: 10, offset: 0 })
    );
    expect(await screen.findByText("Adaptive Solar MPPT Controller")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /View Progress/i }));
    expect(await screen.findByText(/Pipeline Run Details/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Retry$/i }));
    expect(retrySpy).toHaveBeenCalledWith("pipe-9999-0002");

    await user.click(screen.getByRole("button", { name: /^Refresh$/i }));
    expect(await screen.findByText(/No analysis runs found/i)).toBeInTheDocument();
  });
});
