import { Route, Routes } from "react-router-dom";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import * as analysisApi from "../api/analysisApi";
import * as comparisonApi from "../api/comparisonApi";
import * as discoveryApi from "../api/discoveryApi";
import * as inventionApi from "../api/inventionApi";
import * as reportApi from "../api/reportApi";
import { DocumentUploadSection } from "../components/DocumentUploadSection";
import { CreateInventionPage } from "../pages/CreateInventionPage";
import { EditInventionPage } from "../pages/EditInventionPage";
import { InventionDashboardPage } from "../pages/InventionDashboardPage";
import { InventionDetailPage } from "../pages/InventionDetailPage";
import {
  makeAxiosError,
  mockDocumentCompleted,
  mockInventionDraft,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("Invention Management & Document Processing (M3)", () => {
  it("renders dashboard loading, empty state, invention cards, archive, and delete flows", async () => {
    const listSpy = vi
      .spyOn(inventionApi, "listInventions")
      .mockResolvedValueOnce({ items: [], total: 0, limit: 20, offset: 0 })
      .mockResolvedValue({
        items: [
          {
            invention_id: mockInventionDraft.invention_id,
            user_id: mockInventionDraft.user_id,
            title: mockInventionDraft.title,
            technical_field: mockInventionDraft.technical_field,
            status: "draft",
            document_count: 1,
            created_at: mockInventionDraft.created_at,
            updated_at: mockInventionDraft.updated_at,
          },
        ],
        total: 1,
        limit: 20,
        offset: 0,
      });

    const delSpy = vi
      .spyOn(inventionApi, "deleteOrArchiveInvention")
      .mockResolvedValue({ message: "Invention archived.", status: "archived" });

    // First mount -> empty state
    const first = renderWithProviders(<InventionDashboardPage />);
    expect(screen.getByText(/Loading inventions/i)).toBeInTheDocument();
    expect(await screen.findByText(/No inventions found/i)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Create Your First Invention/i })
    ).toHaveAttribute("href", "/inventions/new");
    first.unmount();

    // Second mount -> renders cards and supports status filtering + delete/archive
    const { user } = renderWithProviders(<InventionDashboardPage />);
    expect(await screen.findByText("Adaptive Solar MPPT Controller")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "draft" }));
    await waitFor(() =>
      expect(listSpy).toHaveBeenLastCalledWith(
        expect.objectContaining({ status: "draft", include_archived: false })
      )
    );

    await user.click(screen.getByRole("button", { name: /^Archive$/ }));
    await waitFor(() =>
      expect(delSpy).toHaveBeenCalledWith(mockInventionDraft.invention_id, true)
    );
  });

  it("validates required title and creates an invention successfully", async () => {
    const createSpy = vi
      .spyOn(inventionApi, "createInvention")
      .mockRejectedValueOnce(makeAxiosError(400, "CREATE_FAILED", "Server validation issue."))
      .mockResolvedValueOnce(mockInventionDraft);

    const { user } = renderWithProviders(
      <Routes>
        <Route path="/inventions/new" element={<CreateInventionPage />} />
        <Route
          path="/inventions/:id"
          element={<div>Created Detail: {mockInventionDraft.title}</div>}
        />
      </Routes>,
      { route: "/inventions/new" }
    );

    await screen.findByRole("heading", { name: "New Invention Submission" });

    // Too short title triggers inline client validation
    await user.type(screen.getByLabelText(/Invention Title/i), "AB");
    fireEvent.submit(screen.getByRole("button", { name: "Save as Draft" }).closest("form")!);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invention title must be at least 3 characters."
    );

    // Valid title -> backend error then success navigation
    await user.clear(screen.getByLabelText(/Invention Title/i));
    await user.type(screen.getByLabelText(/Invention Title/i), "Adaptive Solar MPPT Controller");
    await user.click(screen.getByRole("button", { name: "Submit Invention" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Server validation issue.");

    await user.click(screen.getByRole("button", { name: "Save as Draft" }));
    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(2));
    expect(
      await screen.findByText(`Created Detail: ${mockInventionDraft.title}`)
    ).toBeInTheDocument();
  });

  it("loads EditInventionPage and InventionDetailPage actions", async () => {
    vi.spyOn(inventionApi, "getInvention").mockResolvedValue(mockInventionDraft);
    const updateSpy = vi
      .spyOn(inventionApi, "updateInvention")
      .mockResolvedValue({ ...mockInventionDraft, status: "submitted" });

    const editRender = renderWithProviders(
      <Routes>
        <Route path="/inventions/:id/edit" element={<EditInventionPage />} />
        <Route path="/inventions/:id" element={<div>Saved Redirect</div>} />
      </Routes>,
      { route: `/inventions/${mockInventionDraft.invention_id}/edit` }
    );

    expect(await screen.findByDisplayValue(mockInventionDraft.title)).toBeInTheDocument();
    await editRender.user.click(editRender.getByRole("button", { name: "Submit Invention" }));
    await waitFor(() => expect(updateSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Saved Redirect")).toBeInTheDocument();
    editRender.unmount();

    // Detail page mocks sub-sections cleanly
    vi.spyOn(analysisApi, "listAnalysisHistory").mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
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
      legal_disclaimer: "Preliminary research only",
      items: [],
    });
    vi.spyOn(comparisonApi, "listInventionRecommendations").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 0,
      legal_disclaimer: "Preliminary research only",
      items: [],
    });
    vi.spyOn(reportApi, "listInventionReports").mockResolvedValue({
      invention_id: mockInventionDraft.invention_id,
      total: 0,
      items: [],
    });

    const detailRender = renderWithProviders(
      <Routes>
        <Route path="/inventions/:id" element={<InventionDetailPage />} />
      </Routes>,
      { route: `/inventions/${mockInventionDraft.invention_id}` }
    );

    expect(
      await detailRender.findByRole("heading", { name: mockInventionDraft.title })
    ).toBeInTheDocument();
    await detailRender.user.click(detailRender.getByRole("button", { name: "Mark Submitted" }));
    await waitFor(() => expect(updateSpy).toHaveBeenCalledTimes(2));
  });

  it("validates unsupported/oversized document uploads, handles valid PDF upload, text preview, and deletion", async () => {
    const uploadSpy = vi
      .spyOn(inventionApi, "uploadInventionDocument")
      .mockRejectedValueOnce(makeAxiosError(422, "CORRUPT_FILE", "Corrupted PDF stream."))
      .mockResolvedValueOnce(mockDocumentCompleted);
    const deleteDocSpy = vi
      .spyOn(inventionApi, "deleteDocument")
      .mockResolvedValue({ message: "Document deleted." });

    const uploadUser = userEvent.setup({ applyAccept: false });
    const { container, unmount } = renderWithProviders(
      <DocumentUploadSection inventionId={mockInventionDraft.invention_id} documents={[]} />
    );

    expect(screen.getByText(/No documents uploaded yet/i)).toBeInTheDocument();
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;

    // 1. Reject unsupported extension (.exe) without calling upload API
    const badFile = new File(["binary"], "malware.exe", { type: "application/octet-stream" });
    await uploadUser.upload(fileInput, badFile);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Only PDF, DOCX, and TXT files are supported."
    );
    expect(uploadSpy).not.toHaveBeenCalled();

    // 2. Reject file exceeding 10 MB limit
    const bigFile = new File(["x"], "huge.pdf", { type: "application/pdf" });
    Object.defineProperty(bigFile, "size", { value: 11 * 1024 * 1024 });
    await uploadUser.upload(fileInput, bigFile);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "File exceeds the 10 MB maximum size limit."
    );

    // 3. Backend failure & valid upload success
    const validPdf = new File(["%PDF-1.4 content"], "solar_mppt_spec.pdf", {
      type: "application/pdf",
    });
    await uploadUser.upload(fileInput, validPdf);
    expect(await screen.findByRole("alert")).toHaveTextContent("Corrupted PDF stream.");

    await uploadUser.upload(fileInput, validPdf);
    expect(
      await screen.findByText(/Uploaded and extracted 'solar_mppt_spec\.pdf' successfully/i)
    ).toBeInTheDocument();
    unmount();

    // Re-render with populated document to test text view & deletion
    const withDocs = renderWithProviders(
      <DocumentUploadSection
        inventionId={mockInventionDraft.invention_id}
        documents={[mockDocumentCompleted]}
      />
    );
    await withDocs.user.click(
      withDocs.getByRole("button", { name: "View Extracted Text" })
    );
    expect(withDocs.getByText(mockDocumentCompleted.extracted_text!)).toBeInTheDocument();

    await withDocs.user.click(
      withDocs.getByRole("button", { name: `Delete ${mockDocumentCompleted.file_name}` })
    );
    await waitFor(() =>
      expect(deleteDocSpy).toHaveBeenCalledWith(mockDocumentCompleted.document_id)
    );
  });
});
