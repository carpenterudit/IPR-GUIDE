import { Route, Routes } from "react-router-dom";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as learningApi from "../api/learningApi";
import * as supportApi from "../api/supportApi";
import { LearnIprPage } from "../pages/LearnIprPage";
import { LearnTopicDetailPage } from "../pages/LearnTopicDetailPage";
import { SupportCenterPage } from "../pages/SupportCenterPage";
import {
  makeAxiosError,
  mockLearningCategoriesResponse,
  mockLearningTopicDetail,
  mockLearningTopicsResponse,
  mockSupportTicketDetail,
  mockSupportTicketSummary,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("Learn IPR (M8.2) & Support Center (M8.3)", () => {
  it("lists learning topics, filters by search/category, bookmarks, and updates completion progress", async () => {
    const listSpy = vi
      .spyOn(learningApi, "listLearningTopics")
      .mockResolvedValue(mockLearningTopicsResponse);
    vi.spyOn(learningApi, "listLearningCategories").mockResolvedValue(
      mockLearningCategoriesResponse
    );
    const addBmSpy = vi.spyOn(learningApi, "addBookmark").mockResolvedValue({
      bookmark_id: "bm-1",
      topic_id: "top-1",
      slug: "prior-art-search-basics",
      title: "Conducting Effective Prior-Art Searches",
      category: "Prior Art",
      level: "beginner",
      summary: "Learn keyword search",
      created_at: "2026-11-26T10:00:00Z",
    });
    const rmBmSpy = vi.spyOn(learningApi, "removeBookmark").mockResolvedValue(undefined);
    vi.spyOn(learningApi, "getLearningTopicDetail").mockResolvedValue(mockLearningTopicDetail);
    const progSpy = vi.spyOn(learningApi, "updateLearningProgress").mockResolvedValue({
      topic_id: mockLearningTopicDetail.topic_id,
      status: "completed",
      progress_percent: 100,
    });

    const listView = renderWithProviders(<LearnIprPage />, { route: "/learn" });
    expect(
      await screen.findByText("Conducting Effective Prior-Art Searches")
    ).toBeInTheDocument();
    expect(screen.getByText(/Educational Content Only \(Not Legal Advice\)/i)).toBeInTheDocument();

    fireEvent.change(
      screen.getByPlaceholderText(/Search IPR topics, patents, prior-art guides/i),
      { target: { value: "Prior Art" } }
    );
    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ q: "Prior Art" }))
    );

    // Filter by category
    await listView.user.selectOptions(
      screen.getByDisplayValue("All Categories"),
      "Prior Art"
    );
    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ category: "Prior Art" }))
    );

    // Bookmark topic 1 & remove bookmark on topic 2
    await listView.user.click(screen.getByRole("button", { name: "Bookmark topic" }));
    await waitFor(() => expect(addBmSpy).toHaveBeenCalledWith({ topic_id: "top-1" }));

    await listView.user.click(screen.getByRole("button", { name: "Remove bookmark" }));
    await waitFor(() => expect(rmBmSpy).toHaveBeenCalledWith("top-2"));
    listView.unmount();

    // Detail page with official citation + Mark Completed
    const detailView = renderWithProviders(
      <Routes>
        <Route path="/learn/:slug" element={<LearnTopicDetailPage />} />
      </Routes>,
      { route: "/learn/prior-art-search-basics" }
    );

    expect(
      await detailView.findByRole("heading", { name: "Conducting Effective Prior-Art Searches" })
    ).toBeInTheDocument();
    expect(
      detailView.getByText("WIPO Guide to Using Patent Information")
    ).toBeInTheDocument();
    const wipoLink = detailView.getByRole("link", { name: /Official Link/i });
    expect(wipoLink).toHaveAttribute(
      "href",
      "https://www.wipo.int/publications/en/details.jsp?id=4096"
    );
    expect(wipoLink).toHaveAttribute("rel", "noopener noreferrer");

    await detailView.user.click(detailView.getByRole("button", { name: "Mark Completed" }));
    await waitFor(() =>
      expect(progSpy).toHaveBeenCalledWith({
        slug: "prior-art-search-basics",
        status: "completed",
        progress_percent: 100,
      })
    );
  });

  it("renders Support Center tickets, creates a ticket with accessible labels, sends reply, and surfaces upload errors", async () => {
    vi.spyOn(supportApi, "listMySupportTickets").mockResolvedValue({
      items: [mockSupportTicketSummary],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(supportApi, "getSupportTicketDetail").mockResolvedValue(mockSupportTicketDetail);
    const createSpy = vi
      .spyOn(supportApi, "createSupportTicket")
      .mockResolvedValue({
        ...mockSupportTicketDetail,
        ticket_id: "tkt-1002",
        ticket_number: "TKT-2026-002",
        subject: "Rate limit question",
      });
    const replySpy = vi
      .spyOn(supportApi, "replyToSupportTicket")
      .mockResolvedValue({
        message_id: "msg-2",
        ticket_id: "tkt-1001",
        sender_role: "user",
        body: "Attached sample details.",
        created_at: "2026-11-26T10:00:00Z",
      });
    const attachSpy = vi
      .spyOn(supportApi, "uploadTicketAttachment")
      .mockRejectedValueOnce(makeAxiosError(422, "UNSUPPORTED_FILE", "Unsupported attachment."));

    const { user, container } = renderWithProviders(<SupportCenterPage />, { route: "/support" });

    expect(await screen.findByText("TKT-2026-001")).toBeInTheDocument();

    // Accessible labeled form inputs verified via getByLabelText
    await user.type(screen.getByLabelText("Subject"), "Rate limit question");
    await user.selectOptions(screen.getByLabelText("Category"), "Account");
    await user.selectOptions(screen.getByLabelText("Priority"), "high");
    await user.type(
      screen.getByLabelText("Description"),
      "How long does a sliding window reset take?"
    );
    await user.click(screen.getByRole("button", { name: "Submit Ticket" }));

    await waitFor(() =>
      expect(createSpy).toHaveBeenCalledWith({
        subject: "Rate limit question",
        description: "How long does a sliding window reset take?",
        category: "Account",
        priority: "high",
      })
    );
    expect(await screen.findByText(/Created support ticket TKT-2026-002/i)).toBeInTheDocument();

    // Reply submission
    await user.type(screen.getByPlaceholderText("Write a reply..."), "Attached sample details.");
    await user.click(screen.getByRole("button", { name: "Send Reply" }));
    await waitFor(() => expect(replySpy).toHaveBeenCalled());

    // Attachment validation failure from server surfaced cleanly via role="alert"
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    const samplePdf = new File(["pdf bytes"], "evidence.pdf", { type: "application/pdf" });
    await user.upload(fileInput, samplePdf);
    await waitFor(() => expect(attachSpy).toHaveBeenCalled());
    expect(await screen.findByRole("alert")).toHaveTextContent("Unsupported attachment.");
  });
});
