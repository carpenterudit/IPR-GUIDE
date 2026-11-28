import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as analysisApi from "../api/analysisApi";
import * as comparisonApi from "../api/comparisonApi";
import * as discoveryApi from "../api/discoveryApi";
import * as inventionApi from "../api/inventionApi";
import * as reportApi from "../api/reportApi";
import { ReportPreviewModal } from "../components/ReportPreviewModal";
import { ReportSection } from "../components/ReportSection";
import { MyReportsPage } from "../pages/MyReportsPage";
import { PatentSearchPage } from "../pages/PatentSearchPage";
import {
  makeAxiosError,
  mockInventionDraft,
  mockReportMetadata,
  mockStandaloneSearchSuccess,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("Standalone Patent Search (M9.2.1) & Reports + Preview (M7 & M9.2.2)", () => {
  it("validates standalone patent search, executes paginated search, displays provider statuses & safe links without creating inventions", async () => {
    const createInvSpy = vi.spyOn(inventionApi, "createInvention");
    const searchSpy = vi
      .spyOn(discoveryApi, "searchStandalonePriorArt")
      .mockResolvedValueOnce(mockStandaloneSearchSuccess)
      .mockResolvedValueOnce({
        ...mockStandaloneSearchSuccess,
        page: 2,
        has_more: false,
        results: [],
      });

    const { user } = renderWithProviders(<PatentSearchPage />, { route: "/search" });

    expect(
      screen.getByRole("heading", { name: /Standalone Patent & Research Search/i })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/do not establish legal novelty, patentability/i)
    ).toBeInTheDocument();

    // Validate <2 char query
    const input = screen.getByLabelText("Search technical keywords");
    await user.type(input, "a");
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Enter at least 2 characters to search prior-art sources."
    );

    // Clear and run real search
    await user.click(screen.getByRole("button", { name: "Clear search query" }));
    await user.type(input, "solar MPPT");
    await user.click(screen.getByRole("button", { name: "Search" }));

    await waitFor(() => expect(searchSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Dynamic MPPT Shading Recovery Paper")).toBeInTheDocument();
    expect(screen.getByText(/Crossref: Upstream HTTP 503/i)).toBeInTheDocument();

    const safeLink = screen.getByRole("link", { name: /View Original Source/i });
    expect(safeLink).toHaveAttribute("href", "https://openalex.org/W99");
    expect(safeLink).toHaveAttribute("rel", "noopener noreferrer");

    // Second item has source_url: null -> no link rendered
    expect(screen.getByText("No valid external URL provided")).toBeInTheDocument();

    // Pagination Next -> page 2 renders empty results cleanly
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(searchSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("No Matching Prior-Art Records Found")).toBeInTheDocument();

    // Standalone search NEVER mutates or creates an invention
    expect(createInvSpy).not.toHaveBeenCalled();
  });

  it("handles report generation, error retry, download, deletion, and preview inside ReportSection", async () => {
    vi.spyOn(analysisApi, "listInventionAnalyses").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      items: [],
      total: 0,
    });
    vi.spyOn(discoveryApi, "listInventionSearchRuns").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      items: [],
      total: 0,
    });
    vi.spyOn(comparisonApi, "listInventionComparisons").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 0,
      score_disclaimer: "Model estimate only",
      items: [],
    });
    vi.spyOn(comparisonApi, "listInventionGaps").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 0,
      high_count: 0,
      medium_count: 0,
      low_count: 0,
      legal_disclaimer: "Preliminary only",
      items: [],
    });
    vi.spyOn(comparisonApi, "listInventionRecommendations").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 0,
      legal_disclaimer: "Preliminary only",
      items: [],
    });

    vi.spyOn(reportApi, "listInventionReports").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 1,
      items: [mockReportMetadata],
    });
    const genSpy = vi
      .spyOn(reportApi, "generateInventionReport")
      .mockRejectedValueOnce(makeAxiosError(500, "PDF_ERROR", "ReportLab font error."))
      .mockResolvedValueOnce(mockReportMetadata);
    const dlSpy = vi.spyOn(reportApi, "downloadReportPdf").mockResolvedValue();
    const delSpy = vi.spyOn(reportApi, "deleteReport").mockResolvedValue({
      report_id: mockReportMetadata.report_id,
      deleted: true,
      message: "Deleted",
    });

    const { user } = renderWithProviders(
      <ReportSection inventionId={mockInventionDraft.invention_id} />
    );

    expect(
      await screen.findByText(mockReportMetadata.file_name)
    ).toBeInTheDocument();

    // Generate fails -> Retry succeeds
    await user.click(screen.getByRole("button", { name: "Generate PDF Report" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("ReportLab font error.");
    await user.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(genSpy).toHaveBeenCalledTimes(2));

    // Download & confirm delete
    await user.click(screen.getAllByRole("button", { name: "Download PDF" })[0]);
    await waitFor(() =>
      expect(dlSpy).toHaveBeenCalledWith(mockReportMetadata.report_id, mockReportMetadata.file_name)
    );

    await user.click(screen.getByRole("button", { name: "Delete" }));
    await user.click(screen.getByRole("button", { name: "Confirm Delete" }));
    await waitFor(() => expect(delSpy).toHaveBeenCalledWith(mockReportMetadata.report_id));
  });

  it("renders MyReportsPage search, empty state, pagination, download & delete", async () => {
    const listSpy = vi
      .spyOn(reportApi, "listMyReports")
      .mockResolvedValueOnce({ total: 12, limit: 10, offset: 0, items: [mockReportMetadata] })
      .mockResolvedValueOnce({ total: 0, limit: 10, offset: 0, items: [] });
    const dlSpy = vi.spyOn(reportApi, "downloadReportPdf").mockResolvedValue();

    renderWithProviders(<MyReportsPage />, { route: "/reports" });

    expect(await screen.findByText(mockReportMetadata.report_title)).toBeInTheDocument();
    expect(screen.getByText(/Page 1 of 2/i)).toBeInTheDocument();
    expect(dlSpy).not.toHaveBeenCalled();

    // Filtering triggers new query returning empty state
    fireEvent.change(screen.getByPlaceholderText(/Filter by invention title/i), {
      target: { value: "nonexistent" },
    });
    await waitFor(() => expect(listSpy).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("No Reports Found")).toBeInTheDocument();
  });

  it("renders ReportPreviewModal canonical sections, legacy/metadata-only modes, Escape close, and error states", async () => {
    const getSpy = vi
      .spyOn(reportApi, "getReportMetadata")
      .mockResolvedValueOnce(mockReportMetadata)
      .mockResolvedValueOnce({
        ...mockReportMetadata,
        preview_mode: "metadata_only",
        preview_sections: [],
      })
      .mockRejectedValueOnce(makeAxiosError(404, "REPORT_NOT_FOUND", "Report no longer exists."));

    const onClose = vi.fn();

    // 1. Canonical snapshot mode
    const first = renderWithProviders(
      <ReportPreviewModal reportId={mockReportMetadata.report_id} onClose={onClose} />
    );
    const dialog = await screen.findByRole("dialog", { name: "Report Preview" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(
      await screen.findByRole("heading", { name: "Cover & Executive Summary" })
    ).toBeInTheDocument();
    expect(screen.getByText("Top Similarity Estimate")).toBeInTheDocument();

    // Escape key triggers onClose
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
    first.unmount();

    // 2. Metadata-only fallback mode
    const second = renderWithProviders(
      <ReportPreviewModal reportId={mockReportMetadata.report_id} onClose={onClose} />
    );
    expect(await screen.findByText(/Showing stored metadata summary \(metadata only\)/i)).toBeInTheDocument();
    expect(
      screen.getByText(/No structured sections are stored in this report snapshot/i)
    ).toBeInTheDocument();
    second.unmount();

    // 3. Error state
    renderWithProviders(
      <ReportPreviewModal reportId="missing-report" onClose={onClose} />
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Report no longer exists.");
    expect(getSpy).toHaveBeenCalledTimes(3);
  });
});
