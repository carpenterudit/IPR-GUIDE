import { apiClient } from "./client";
import {
  SupportMessage,
  SupportTicketDetail,
  SupportTicketListResponse,
  TicketCategory,
  TicketPriority,
  TicketStatus,
} from "../types/api";

export async function createSupportTicket(payload: {
  subject: string;
  description: string;
  category: TicketCategory;
  priority: TicketPriority;
}): Promise<SupportTicketDetail> {
  const { data } = await apiClient.post<SupportTicketDetail>("/support/tickets", payload);
  return data;
}

export async function listMySupportTickets(params: {
  status?: TicketStatus;
  limit?: number;
  offset?: number;
} = {}): Promise<SupportTicketListResponse> {
  const { data } = await apiClient.get<SupportTicketListResponse>("/support/tickets", {
    params,
  });
  return data;
}

export async function getSupportTicketDetail(ticketId: string): Promise<SupportTicketDetail> {
  const { data } = await apiClient.get<SupportTicketDetail>(`/support/tickets/${ticketId}`);
  return data;
}

export async function replyToSupportTicket(
  ticketId: string,
  body: string
): Promise<SupportMessage> {
  const { data } = await apiClient.post<SupportMessage>(
    `/support/tickets/${ticketId}/messages`,
    { body }
  );
  return data;
}

export async function uploadTicketAttachment(
  ticketId: string,
  file: File,
  body?: string
): Promise<SupportMessage> {
  const form = new FormData();
  form.append("file", file);
  if (body && body.trim()) {
    form.append("body", body.trim());
  }
  const { data } = await apiClient.post<SupportMessage>(
    `/support/tickets/${ticketId}/attachments`,
    form,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return data;
}
