import { apiClient } from "./client";
import {
  AdminActivityListResponse,
  AdminDashboardResponse,
  AdminDataSource,
  AdminDataSourceHealthCheckResponse,
  AdminDataSourceListResponse,
  AdminSystemLogDetail,
  AdminSystemLogListResponse,
  AdminUpdateDataSourcePayload,
  AdminUserDetail,
  AdminUserListResponse,
  AdminUserSummary,
  SupportMessage,
  SupportTicketDetail,
  SupportTicketListResponse,
  SystemLogLevel,
  TicketCategory,
  TicketPriority,
  TicketStatus,
  UserRole,
} from "../types/api";

export async function getAdminDashboard(): Promise<AdminDashboardResponse> {
  const { data } = await apiClient.get<AdminDashboardResponse>("/admin/dashboard");
  return data;
}

export async function listAdminUsers(params: {
  q?: string;
  role?: UserRole;
  is_active?: boolean;
  limit?: number;
  offset?: number;
} = {}): Promise<AdminUserListResponse> {
  const { data } = await apiClient.get<AdminUserListResponse>("/admin/users", { params });
  return data;
}

export async function getAdminUserDetail(userId: string): Promise<AdminUserDetail> {
  const { data } = await apiClient.get<AdminUserDetail>(`/admin/users/${userId}`);
  return data;
}

export async function updateAdminUserRole(
  userId: string,
  role: UserRole
): Promise<AdminUserSummary> {
  const { data } = await apiClient.patch<AdminUserSummary>(`/admin/users/${userId}/role`, {
    role,
  });
  return data;
}

export async function updateAdminUserStatus(
  userId: string,
  is_active: boolean,
  reason?: string
): Promise<AdminUserSummary> {
  const { data } = await apiClient.patch<AdminUserSummary>(`/admin/users/${userId}/status`, {
    is_active,
    reason,
  });
  return data;
}

export async function listAdminActivity(params: {
  action?: string;
  target_type?: string;
  limit?: number;
  offset?: number;
} = {}): Promise<AdminActivityListResponse> {
  const { data } = await apiClient.get<AdminActivityListResponse>("/admin/activity", { params });
  return data;
}

export async function listAdminSupportTickets(params: {
  status?: TicketStatus;
  category?: TicketCategory;
  priority?: TicketPriority;
  q?: string;
  limit?: number;
  offset?: number;
} = {}): Promise<SupportTicketListResponse> {
  const { data } = await apiClient.get<SupportTicketListResponse>("/admin/support/tickets", {
    params,
  });
  return data;
}

export async function adminUpdateTicket(
  ticketId: string,
  payload: {
    status?: TicketStatus;
    priority?: TicketPriority;
    assigned_admin_id?: string | null;
  }
): Promise<SupportTicketDetail> {
  const { data } = await apiClient.patch<SupportTicketDetail>(
    `/admin/support/tickets/${ticketId}`,
    payload
  );
  return data;
}

export async function adminReplyTicket(
  ticketId: string,
  payload: { body: string; status?: TicketStatus }
): Promise<SupportMessage> {
  const { data } = await apiClient.post<SupportMessage>(
    `/admin/support/tickets/${ticketId}/messages`,
    payload
  );
  return data;
}

export async function listAdminDataSources(): Promise<AdminDataSourceListResponse> {
  const { data } = await apiClient.get<AdminDataSourceListResponse>("/admin/data-sources");
  return data;
}

export async function getAdminDataSource(sourceId: string): Promise<AdminDataSource> {
  const { data } = await apiClient.get<AdminDataSource>(`/admin/data-sources/${sourceId}`);
  return data;
}

export async function updateAdminDataSource(
  sourceId: string,
  payload: AdminUpdateDataSourcePayload
): Promise<AdminDataSource> {
  const { data } = await apiClient.patch<AdminDataSource>(
    `/admin/data-sources/${sourceId}`,
    payload
  );
  return data;
}

export async function checkAdminDataSourceHealth(
  sourceId: string
): Promise<AdminDataSourceHealthCheckResponse> {
  const { data } = await apiClient.post<AdminDataSourceHealthCheckResponse>(
    `/admin/data-sources/${sourceId}/health-check`
  );
  return data;
}

export async function listAdminSystemLogs(params: {
  level?: SystemLogLevel;
  module?: string;
  q?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
} = {}): Promise<AdminSystemLogListResponse> {
  const { data } = await apiClient.get<AdminSystemLogListResponse>("/admin/system-logs", {
    params,
  });
  return data;
}

export async function getAdminSystemLogDetail(logId: string): Promise<AdminSystemLogDetail> {
  const { data } = await apiClient.get<AdminSystemLogDetail>(`/admin/system-logs/${logId}`);
  return data;
}
