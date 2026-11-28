import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  CheckCircle2,
  ClipboardCheck,
  Database,
  LifeBuoy,
  Loader2,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import { AdminSubNav } from "../components/AdminSubNav";
import {
  adminReplyTicket,
  adminUpdateTicket,
  getAdminDashboard,
  getAdminUserDetail,
  listAdminActivity,
  listAdminSupportTickets,
  listAdminUsers,
  updateAdminUserRole,
  updateAdminUserStatus,
} from "../api/adminApi";
import { extractApiErrorMessage } from "../api/client";
import { getSupportTicketDetail } from "../api/supportApi";
import { useAuth } from "../context/AuthContext";
import { TicketPriority, TicketStatus, UserRole } from "../types/api";

type AdminTab = "overview" | "users" | "tickets" | "activity";

const VALID_TABS = new Set<AdminTab>(["overview", "users", "tickets", "activity"]);

export function AdminDashboardPage() {
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const rawTab = searchParams.get("tab") as AdminTab | null;
  const tab: AdminTab = rawTab && VALID_TABS.has(rawTab) ? rawTab : "overview";

  // Users state
  const [userSearch, setUserSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<"" | UserRole>("");
  const [selectedUserId, setSelectedUserId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  // Tickets state
  const [ticketStatusFilter, setTicketStatusFilter] = useState<"" | TicketStatus>("");
  const [ticketPriorityFilter, setTicketPriorityFilter] = useState<"" | TicketPriority>("");
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  const [replyNextStatus, setReplyNextStatus] = useState<TicketStatus>("In Progress");

  const dashboardQuery = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: getAdminDashboard,
  });

  const usersQuery = useQuery({
    queryKey: ["admin-users", userSearch, roleFilter],
    queryFn: () =>
      listAdminUsers({
        q: userSearch || undefined,
        role: roleFilter || undefined,
        limit: 50,
      }),
    enabled: tab === "users" || tab === "overview",
  });

  const userDetailQuery = useQuery({
    queryKey: ["admin-user-detail", selectedUserId],
    queryFn: () => getAdminUserDetail(selectedUserId!),
    enabled: Boolean(selectedUserId),
  });

  const ticketsQuery = useQuery({
    queryKey: ["admin-tickets", ticketStatusFilter, ticketPriorityFilter],
    queryFn: () =>
      listAdminSupportTickets({
        status: ticketStatusFilter || undefined,
        priority: ticketPriorityFilter || undefined,
        limit: 50,
      }),
    enabled: tab === "tickets",
  });

  const ticketDetailQuery = useQuery({
    queryKey: ["support-ticket-detail", selectedTicketId],
    queryFn: () => getSupportTicketDetail(selectedTicketId!),
    enabled: Boolean(selectedTicketId) && tab === "tickets",
  });

  const activityQuery = useQuery({
    queryKey: ["admin-activity"],
    queryFn: () => listAdminActivity({ limit: 40 }),
    enabled: tab === "activity",
  });

  const roleMutation = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: UserRole }) =>
      updateAdminUserRole(userId, role),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
      if (selectedUserId) {
        void queryClient.invalidateQueries({ queryKey: ["admin-user-detail", selectedUserId] });
      }
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to update user role.")),
  });

  const statusMutation = useMutation({
    mutationFn: ({ userId, isActive }: { userId: string; isActive: boolean }) =>
      updateAdminUserStatus(userId, isActive),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
      if (selectedUserId) {
        void queryClient.invalidateQueries({ queryKey: ["admin-user-detail", selectedUserId] });
      }
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to update user status.")),
  });

  const ticketUpdateMutation = useMutation({
    mutationFn: ({
      ticketId,
      status,
      assignedAdminId,
    }: {
      ticketId: string;
      status?: TicketStatus;
      assignedAdminId?: string | null;
    }) => adminUpdateTicket(ticketId, { status, assigned_admin_id: assignedAdminId }),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-tickets"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
      if (selectedTicketId) {
        void queryClient.invalidateQueries({ queryKey: ["support-ticket-detail", selectedTicketId] });
      }
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to update ticket.")),
  });

  const ticketReplyMutation = useMutation({
    mutationFn: ({ ticketId, body, status }: { ticketId: string; body: string; status: TicketStatus }) =>
      adminReplyTicket(ticketId, { body, status }),
    onSuccess: () => {
      setActionError(null);
      setReplyText("");
      void queryClient.invalidateQueries({ queryKey: ["admin-tickets"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
      if (selectedTicketId) {
        void queryClient.invalidateQueries({ queryKey: ["support-ticket-detail", selectedTicketId] });
      }
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to send reply.")),
  });

  const dash = dashboardQuery.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900">
            <ShieldCheck className="h-6 w-6 text-indigo-600" />
            Administration &amp; Platform Governance
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Live database metrics, RBAC user management, support triage, data-source governance, and logs.
          </p>
        </div>
      </div>

      <AdminSubNav />

      {actionError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {actionError}
        </div>
      )}

      {dashboardQuery.isLoading && (
        <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading live administration metrics...
        </div>
      )}

      {dashboardQuery.isError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {extractApiErrorMessage(dashboardQuery.error, "Unable to load admin dashboard.")}
        </div>
      )}

      {tab === "overview" && dash && (
        <div className="space-y-6">
          {/* System Health */}
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <Database className="h-4 w-4 text-indigo-600" />
                PostgreSQL 16
              </div>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-slate-900">
                {dash.system_health.postgres_status === "healthy" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : (
                  <ShieldAlert className="h-4 w-4 text-rose-600" />
                )}
                {dash.system_health.postgres_status}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <Activity className="h-4 w-4 text-indigo-600" />
                Redis Cache / Limiter
              </div>
              <div className="mt-2 flex items-center gap-2 text-sm font-semibold text-slate-900">
                {dash.system_health.redis_status === "healthy" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : (
                  <ShieldAlert className="h-4 w-4 text-amber-600" />
                )}
                {dash.system_health.redis_status}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Active Rate-Limit Store
              </div>
              <div className="mt-2 text-sm font-semibold capitalize text-slate-900">
                {dash.system_health.rate_limit_backend}
              </div>
            </div>
          </div>

          {/* KPI Grid from Real DB Counts */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Registered Users", `${dash.stats.total_users} (${dash.stats.active_users} active)`],
              ["Active Admins", String(dash.stats.admin_users)],
              ["Submitted Inventions", String(dash.stats.total_inventions)],
              ["AI Analyses", String(dash.stats.total_analyses)],
              ["Prior-Art Searches", String(dash.stats.total_prior_art_searches)],
              ["Similarity Comparisons", String(dash.stats.total_comparisons)],
              ["Generated PDF Reports", String(dash.stats.total_reports)],
              [
                "Support Queue",
                `${dash.stats.open_support_tickets} Open · ${dash.stats.in_progress_support_tickets} Active`,
              ],
            ].map(([label, value]) => (
              <div key={label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="text-xs font-medium text-slate-500">{label}</div>
                <div className="mt-1.5 text-xl font-bold text-slate-900">{value}</div>
              </div>
            ))}
          </div>

          {/* Recent Admin Activity */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">Recent Administrative Activity</h2>
            {dash.recent_activity.length === 0 ? (
              <p className="mt-3 text-sm text-slate-500">
                No administrative actions have been logged yet.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-slate-100">
                {dash.recent_activity.map((item) => (
                  <div key={item.activity_id} className="flex flex-wrap justify-between gap-2 py-2.5 text-sm">
                    <div>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                        {item.action}
                      </span>{" "}
                      <span className="text-slate-800">{item.summary}</span>
                      {item.actor_email && (
                        <span className="ml-2 text-xs text-slate-500">by {item.actor_email}</span>
                      )}
                    </div>
                    <span className="text-xs text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "users" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={userSearch}
                  onChange={(e) => setUserSearch(e.target.value)}
                  placeholder="Search by name or email..."
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <select
                aria-label="Filter users by role"
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value as "" | UserRole)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="">All Roles</option>
                <option value="user">User</option>
                <option value="admin">Admin</option>
              </select>
            </div>

            <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
              {usersQuery.isLoading ? (
                <div className="flex items-center gap-2 p-6 text-sm text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                  Loading users...
                </div>
              ) : (usersQuery.data?.items ?? []).length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No matching users found.</div>
              ) : (
                <div className="divide-y divide-slate-200">
                  {(usersQuery.data?.items ?? []).map((u) => {
                    const isSelf = u.user_id === currentUser?.user_id;
                    return (
                      <div
                        key={u.user_id}
                        className="flex flex-wrap items-center justify-between gap-3 p-4 hover:bg-slate-50/70"
                      >
                        <button
                          type="button"
                          onClick={() => setSelectedUserId(u.user_id)}
                          className="text-left"
                        >
                          <div className="flex items-center gap-2">
                            <Users className="h-4 w-4 text-slate-400" />
                            <span className="font-semibold text-slate-900">{u.name}</span>
                            <span className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold uppercase text-indigo-700">
                              {u.role}
                            </span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                                u.is_active
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-rose-50 text-rose-700"
                              }`}
                            >
                              {u.is_active ? "Active" : "Deactivated"}
                            </span>
                            {isSelf && (
                              <span className="text-[11px] text-slate-400">(You)</span>
                            )}
                          </div>
                          <div className="mt-0.5 text-xs text-slate-500">
                            {u.email} · {u.activity.invention_count} inventions ·{" "}
                            {u.activity.report_count} reports · Joined{" "}
                            {new Date(u.created_at).toLocaleDateString()}
                          </div>
                        </button>

                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            aria-label={`Role for ${u.name}`}
                            disabled={isSelf || roleMutation.isPending}
                            value={u.role}
                            onChange={(e) =>
                              roleMutation.mutate({
                                userId: u.user_id,
                                role: e.target.value as UserRole,
                              })
                            }
                            className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-50"
                          >
                            <option value="user">user</option>
                            <option value="admin">admin</option>
                          </select>

                          <button
                            type="button"
                            disabled={isSelf || statusMutation.isPending}
                            onClick={() =>
                              statusMutation.mutate({
                                userId: u.user_id,
                                isActive: !u.is_active,
                              })
                            }
                            className={`rounded border px-2.5 py-1 text-xs font-medium disabled:opacity-50 ${
                              u.is_active
                                ? "border-rose-200 text-rose-700 hover:bg-rose-50"
                                : "border-emerald-200 text-emerald-700 hover:bg-emerald-50"
                            }`}
                          >
                            {u.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              Selected User Details
            </h3>
            {!selectedUserId ? (
              <p className="mt-3 text-sm text-slate-500">
                Click any user record on the left to inspect account activity and recent changes.
              </p>
            ) : userDetailQuery.isLoading ? (
              <div className="mt-4 flex items-center gap-2 text-xs text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                Loading user details...
              </div>
            ) : userDetailQuery.data ? (
              <div className="mt-3 space-y-3 text-sm">
                <div>
                  <div className="font-semibold text-slate-900">{userDetailQuery.data.name}</div>
                  <div className="text-xs text-slate-500">{userDetailQuery.data.email}</div>
                  <div className="mt-1 text-xs text-slate-600">
                    Category: {userDetailQuery.data.user_category}
                    {userDetailQuery.data.organization
                      ? ` · ${userDetailQuery.data.organization}`
                      : ""}
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded bg-slate-50 p-2">
                    Inventions: <strong>{userDetailQuery.data.activity.invention_count}</strong>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    Analyses: <strong>{userDetailQuery.data.activity.analysis_count}</strong>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    Searches: <strong>{userDetailQuery.data.activity.search_run_count}</strong>
                  </div>
                  <div className="rounded bg-slate-50 p-2">
                    Reports: <strong>{userDetailQuery.data.activity.report_count}</strong>
                  </div>
                </div>
                <div>
                  <div className="text-xs font-semibold text-slate-600">Recent Admin Actions</div>
                  {userDetailQuery.data.recent_admin_actions.length === 0 ? (
                    <p className="mt-1 text-xs text-slate-400">None recorded.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-xs text-slate-600">
                      {userDetailQuery.data.recent_admin_actions.map((act) => (
                        <li key={act.activity_id}>
                          • {act.summary} ({new Date(act.created_at).toLocaleDateString()})
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {tab === "tickets" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="space-y-4">
            <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <select
                value={ticketStatusFilter}
                onChange={(e) => setTicketStatusFilter(e.target.value as "" | TicketStatus)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="Open">Open</option>
                <option value="In Progress">In Progress</option>
                <option value="Waiting for User">Waiting for User</option>
                <option value="Resolved">Resolved</option>
                <option value="Closed">Closed</option>
              </select>
              <select
                value={ticketPriorityFilter}
                onChange={(e) => setTicketPriorityFilter(e.target.value as "" | TicketPriority)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs"
              >
                <option value="">All Priorities</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="urgent">urgent</option>
              </select>
            </div>

            <div className="space-y-2">
              {ticketsQuery.isLoading ? (
                <div className="flex items-center gap-2 p-4 text-sm text-slate-500">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                  Loading support queue...
                </div>
              ) : (ticketsQuery.data?.items ?? []).length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500">
                  No support tickets match the active filters.
                </div>
              ) : (
                (ticketsQuery.data?.items ?? []).map((t) => (
                  <button
                    key={t.ticket_id}
                    type="button"
                    onClick={() => setSelectedTicketId(t.ticket_id)}
                    className={`w-full rounded-xl border bg-white p-4 text-left shadow-sm transition ${
                      selectedTicketId === t.ticket_id
                        ? "border-indigo-500 ring-1 ring-indigo-500"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 text-xs font-semibold text-indigo-700">
                        <LifeBuoy className="h-3.5 w-3.5" />
                        {t.ticket_number} · {t.category}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                        {t.status} · {t.priority}
                      </span>
                    </div>
                    <div className="mt-1 font-semibold text-slate-900">{t.subject}</div>
                    <div className="mt-1 text-xs text-slate-500">
                      From: {t.user_email ?? t.user_name ?? "User"} ·{" "}
                      {new Date(t.created_at).toLocaleString()}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            {!selectedTicketId ? (
              <p className="text-sm text-slate-500">
                Select a ticket on the left to inspect its thread, update status, or reply.
              </p>
            ) : ticketDetailQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-slate-500">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                Loading ticket thread...
              </div>
            ) : ticketDetailQuery.data ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 pb-3">
                  <div>
                    <div className="text-xs font-semibold text-indigo-700">
                      {ticketDetailQuery.data.ticket_number}
                    </div>
                    <h3 className="text-base font-semibold text-slate-900">
                      {ticketDetailQuery.data.subject}
                    </h3>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={ticketDetailQuery.data.status}
                      onChange={(e) =>
                        ticketUpdateMutation.mutate({
                          ticketId: ticketDetailQuery.data!.ticket_id,
                          status: e.target.value as TicketStatus,
                        })
                      }
                      className="rounded border border-slate-300 px-2 py-1 text-xs"
                    >
                      <option value="Open">Open</option>
                      <option value="In Progress">In Progress</option>
                      <option value="Waiting for User">Waiting for User</option>
                      <option value="Resolved">Resolved</option>
                      <option value="Closed">Closed</option>
                    </select>
                    {currentUser && ticketDetailQuery.data.assigned_admin_id !== currentUser.user_id && (
                      <button
                        type="button"
                        onClick={() =>
                          ticketUpdateMutation.mutate({
                            ticketId: ticketDetailQuery.data!.ticket_id,
                            assignedAdminId: currentUser.user_id,
                          })
                        }
                        className="rounded border border-indigo-200 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
                      >
                        Assign to Me
                      </button>
                    )}
                  </div>
                </div>

                <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
                  {ticketDetailQuery.data.messages.map((m) => (
                    <div
                      key={m.message_id}
                      className={`rounded-lg border p-3 text-xs ${
                        m.sender_role === "admin"
                          ? "border-indigo-200 bg-indigo-50/50"
                          : "border-slate-200 bg-slate-50"
                      }`}
                    >
                      <div className="flex justify-between font-semibold text-slate-700">
                        <span>
                          {m.sender_name ?? m.sender_role} ({m.sender_role})
                        </span>
                        <span className="font-normal text-slate-400">
                          {new Date(m.created_at).toLocaleString()}
                        </span>
                      </div>
                      <p className="mt-1 whitespace-pre-wrap text-slate-800">{m.body}</p>
                      {m.attachment_file_name && (
                        <div className="mt-1 text-[11px] text-indigo-700">
                          Attachment: {m.attachment_file_name}
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!replyText.trim()) return;
                    ticketReplyMutation.mutate({
                      ticketId: ticketDetailQuery.data!.ticket_id,
                      body: replyText.trim(),
                      status: replyNextStatus,
                    });
                  }}
                  className="space-y-2 border-t border-slate-200 pt-3"
                >
                  <textarea
                    rows={3}
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    placeholder="Write official admin response..."
                    className="w-full rounded-lg border border-slate-300 p-2.5 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <select
                      value={replyNextStatus}
                      onChange={(e) => setReplyNextStatus(e.target.value as TicketStatus)}
                      className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                    >
                      <option value="In Progress">Set Status: In Progress</option>
                      <option value="Waiting for User">Set Status: Waiting for User</option>
                      <option value="Resolved">Set Status: Resolved</option>
                      <option value="Closed">Set Status: Closed</option>
                    </select>
                    <button
                      type="submit"
                      disabled={ticketReplyMutation.isPending || !replyText.trim()}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <Send className="h-3.5 w-3.5" />
                      Send Admin Reply
                    </button>
                  </div>
                </form>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {tab === "activity" && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <ClipboardCheck className="h-5 w-5 text-indigo-600" />
            Administrative Audit Trail
          </h2>
          {activityQuery.isLoading ? (
            <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Loading audit log...
            </div>
          ) : (activityQuery.data?.items ?? []).length === 0 ? (
            <p className="mt-4 text-sm text-slate-500">No audit entries recorded yet.</p>
          ) : (
            <div className="mt-4 divide-y divide-slate-100">
              {(activityQuery.data?.items ?? []).map((entry) => (
                <div key={entry.activity_id} className="flex flex-wrap justify-between gap-2 py-3 text-sm">
                  <div>
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                      {entry.action}
                    </span>
                    <span className="ml-2 text-slate-800">{entry.summary}</span>
                    <div className="mt-0.5 text-xs text-slate-500">
                      Actor: {entry.actor_email ?? "System"} · Target: {entry.target_type}:{entry.target_id}
                    </div>
                  </div>
                  <span className="text-xs text-slate-400">
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
