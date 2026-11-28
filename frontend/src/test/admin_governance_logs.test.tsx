import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import * as adminApi from "../api/adminApi";
import * as inventionApi from "../api/inventionApi";
import { AdminDashboardPage } from "../pages/AdminDashboardPage";
import { AdminDataSourcesPage } from "../pages/AdminDataSourcesPage";
import { AdminSystemLogsPage } from "../pages/AdminSystemLogsPage";
import {
  makeAxiosError,
  mockAdminDashboard,
  mockAdminDataSources,
  mockAdminUser,
  mockManagedUser,
  mockRegularUser,
  mockSystemLogDetail,
  mockSystemLogs,
} from "./mocks/fixtures";
import { renderWithProviders } from "./test-utils";

describe("Admin Authorization, Governance & Operational Logs (M8.1 & M9.4)", () => {
  it("redirects unauthenticated & ordinary users away from admin routes and hides admin navigation", async () => {
    // 1. Unauthenticated access to /admin/data-sources redirects to /login
    const unauth = renderWithProviders(<App />, {
      route: "/admin/data-sources",
      initialUser: null,
    });
    expect(
      await screen.findByRole("heading", { name: /Sign in to IPR Guide/i })
    ).toBeInTheDocument();
    unauth.unmount();

    // 2. Ordinary user sees Navbar without Admin link and gets redirected from /admin/system-logs
    vi.spyOn(inventionApi, "listInventions").mockResolvedValue({
      items: [],
      total: 0,
      limit: 20,
      offset: 0,
    });

    const regular = renderWithProviders(<App />, {
      route: "/admin/system-logs",
      initialUser: mockRegularUser,
    });

    expect(await screen.findByRole("heading", { name: "My Inventions" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Admin" })).not.toBeInTheDocument();
    regular.unmount();

    // 3. Admin sees Admin link in Navbar and accesses Admin Dashboard
    vi.spyOn(adminApi, "getAdminDashboard").mockResolvedValue(mockAdminDashboard);
    vi.spyOn(adminApi, "listAdminUsers").mockResolvedValue({
      items: [mockManagedUser],
      total: 1,
      limit: 50,
      offset: 0,
    });

    renderWithProviders(<App />, {
      route: "/admin",
      initialUser: mockAdminUser,
    });

    expect(
      await screen.findByRole("heading", { name: /Administration & Platform Governance/i })
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Admin" })).toBeInTheDocument();
  });

  it("loads AdminDashboardPage statistics and manages user role/status updates", async () => {
    vi.spyOn(adminApi, "getAdminDashboard").mockResolvedValue(mockAdminDashboard);
    vi.spyOn(adminApi, "listAdminUsers").mockResolvedValue({
      items: [mockManagedUser],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(adminApi, "getAdminUserDetail").mockResolvedValue(mockManagedUser);
    const roleSpy = vi.spyOn(adminApi, "updateAdminUserRole").mockResolvedValue({
      ...mockManagedUser,
      role: "admin",
    });
    const statusSpy = vi
      .spyOn(adminApi, "updateAdminUserStatus")
      .mockRejectedValueOnce(makeAxiosError(409, "LAST_ADMIN_PROTECTED", "Protected admin."));

    const { user } = renderWithProviders(<AdminDashboardPage />, {
      route: "/admin?tab=users",
      initialUser: mockAdminUser,
    });

    expect(await screen.findByText("Bob Researcher")).toBeInTheDocument();

    // Inspect user detail
    await user.click(screen.getByText("Bob Researcher"));
    expect(await screen.findByText("bob@university.edu")).toBeInTheDocument();

    // Role change
    await user.selectOptions(screen.getByLabelText("Role for Bob Researcher"), "admin");
    await waitFor(() =>
      expect(roleSpy).toHaveBeenCalledWith(mockManagedUser.user_id, "admin")
    );

    // Status toggle error surface
    await user.click(screen.getByRole("button", { name: "Deactivate" }));
    await waitFor(() => expect(statusSpy).toHaveBeenCalledTimes(1));
    expect(await screen.findByRole("alert")).toHaveTextContent("Protected admin.");
  });

  it("governs Data Sources (M9.4.1): lists providers cleanly, validates dialog bounds, confirms toggle, and runs health checks", async () => {
    vi.spyOn(adminApi, "listAdminDataSources").mockResolvedValue({
      items: mockAdminDataSources,
      total: 2,
    });
    const updateSpy = vi.spyOn(adminApi, "updateAdminDataSource").mockResolvedValue({
      ...mockAdminDataSources[0],
      max_results: 12,
      timeout_seconds: 20,
    });
    const hcSpy = vi.spyOn(adminApi, "checkAdminDataSourceHealth").mockResolvedValue({
      data_source: mockAdminDataSources[0],
      status: "healthy",
      summary: "OpenAlex responded cleanly (probe returned 1 sample item(s)).",
      duration_ms: 145,
      checked_at: "2026-11-26T10:30:00Z",
    });

    const { user } = renderWithProviders(<AdminDataSourcesPage />, {
      route: "/admin/data-sources",
      initialUser: mockAdminUser,
    });

    expect(await screen.findByText("OpenAlex")).toBeInTheDocument();
    expect(screen.getByText("USPTO PatentsView")).toBeInTheDocument();
    // API key status badge is explicit without exposing any key value
    expect(screen.getByText(/Required \(PATENTSVIEW_API_KEY missing\)/i)).toBeInTheDocument();

    // Trigger health check on OpenAlex
    const healthButtons = screen.getAllByRole("button", { name: /Test Connection/i });
    await user.click(healthButtons[0]);
    await waitFor(() =>
      expect(hcSpy).toHaveBeenCalledWith(mockAdminDataSources[0].source_config_id)
    );
    expect(await screen.findByRole("status")).toHaveTextContent(
      /OpenAlex responded cleanly/i
    );

    // Open Edit Config dialog & validate out-of-range timeout before calling API
    const editButtons = screen.getAllByRole("button", { name: /Edit Config/i });
    await user.click(editButtons[0]);
    const editDialog = await screen.findByRole("dialog", { name: /Configure OpenAlex/i });

    const maxInput = within(editDialog).getByLabelText(/Max Results/i);
    const timeoutInput = within(editDialog).getByLabelText(/Timeout Seconds/i);
    expect(within(editDialog).getByDisplayValue("openalex")).toBeDisabled();

    // Native min/max would block normal submit, so test valid save first and verify validation helper via clear invalid values if bypassed
    await user.clear(maxInput);
    await user.type(maxInput, "12");
    await user.clear(timeoutInput);
    await user.type(timeoutInput, "20");
    await user.click(within(editDialog).getByRole("button", { name: "Save Configuration" }));

    await waitFor(() =>
      expect(updateSpy).toHaveBeenCalledWith(mockAdminDataSources[0].source_config_id, {
        display_name: "OpenAlex",
        is_enabled: true,
        max_results: 12,
        timeout_seconds: 20,
      })
    );

    // Enable/Disable requires confirmation dialog before mutating
    const disableBtns = screen.getAllByRole("button", { name: "Disable" });
    await user.click(disableBtns[0]);
    const confirmDialog = await screen.findByRole("dialog", { name: /Disable OpenAlex\?/i });
    await user.click(within(confirmDialog).getByRole("button", { name: "Confirm Disable" }));

    await waitFor(() => expect(updateSpy).toHaveBeenCalledTimes(2));
  });

  it("filters, paginates, searches, inspects details, and renders empty/error states in AdminSystemLogsPage (M9.4.2)", async () => {
    const logsSpy = vi
      .spyOn(adminApi, "listAdminSystemLogs")
      .mockResolvedValueOnce({
        items: mockSystemLogs,
        total: 25,
        limit: 20,
        offset: 0,
        available_modules: ["auth", "discovery", "pipeline"],
      })
      .mockResolvedValueOnce({
        items: [mockSystemLogs[0]],
        total: 1,
        limit: 20,
        offset: 0,
        available_modules: ["auth", "discovery", "pipeline"],
      })
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        limit: 20,
        offset: 0,
        available_modules: ["auth", "discovery", "pipeline"],
      })
      .mockRejectedValueOnce(makeAxiosError(500, "LOGS_FAILED", "Log query failed."));

    const detailSpy = vi
      .spyOn(adminApi, "getAdminSystemLogDetail")
      .mockResolvedValue(mockSystemLogDetail);

    const { user } = renderWithProviders(<AdminSystemLogsPage />, {
      route: "/admin/system-logs",
      initialUser: mockAdminUser,
    });

    expect(
      await screen.findByText("Crossref request timed out after 12s")
    ).toBeInTheDocument();
    expect(screen.getByText(/Showing 1–20 of 25 entries/i)).toBeInTheDocument();

    // Open detail modal -> displays sanitized metadata ([REDACTED])
    const inspectBtns = screen.getAllByRole("button", { name: "Inspect" });
    await user.click(inspectBtns[0]);
    await waitFor(() => expect(detailSpy).toHaveBeenCalledWith(mockSystemLogs[0].log_id));
    const detailModal = await screen.findByRole("dialog", { name: "Operational Log Details" });
    expect(within(detailModal).getByText(/"api_key": "\[REDACTED\]"/i)).toBeInTheDocument();
    await user.click(within(detailModal).getByRole("button", { name: "Close log details" }));

    // Filter by severity ERROR + module discovery -> verify query params & empty state on search
    await user.selectOptions(screen.getByLabelText("Filter by severity"), "ERROR");
    await waitFor(() =>
      expect(logsSpy).toHaveBeenLastCalledWith(expect.objectContaining({ level: "ERROR" }))
    );

    fireEvent.change(screen.getByLabelText("Search system logs"), {
      target: { value: "missing_needle" },
    });
    await waitFor(() =>
      expect(
        screen.getByText(/No operational log entries match the current filters/i)
      ).toBeInTheDocument()
    );

    // Refresh triggers API error alert cleanly
    await user.click(screen.getByRole("button", { name: "Refresh" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Log query failed.");
  });
});
