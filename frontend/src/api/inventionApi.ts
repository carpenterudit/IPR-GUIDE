import {
  DocumentListResponse,
  DocumentMetadata,
  Invention,
  InventionListResponse,
  InventionPayload,
  InventionStatus,
} from "../types/api";
import { apiClient } from "./client";

export interface ListInventionsParams {
  status?: InventionStatus;
  q?: string;
  include_archived?: boolean;
  limit?: number;
  offset?: number;
}

export async function listInventions(
  params: ListInventionsParams = {}
): Promise<InventionListResponse> {
  const { data } = await apiClient.get<InventionListResponse>("/inventions", { params });
  return data;
}

export async function getInvention(inventionId: string): Promise<Invention> {
  const { data } = await apiClient.get<Invention>(`/inventions/${inventionId}`);
  return data;
}

export async function createInvention(payload: InventionPayload): Promise<Invention> {
  const { data } = await apiClient.post<Invention>("/inventions", payload);
  return data;
}

export async function updateInvention(
  inventionId: string,
  payload: Partial<InventionPayload>
): Promise<Invention> {
  const { data } = await apiClient.patch<Invention>(`/inventions/${inventionId}`, payload);
  return data;
}

export async function deleteOrArchiveInvention(
  inventionId: string,
  archiveOnly = false
): Promise<{ message: string; status: string }> {
  const { data } = await apiClient.delete<{ message: string; status: string }>(
    `/inventions/${inventionId}`,
    { params: { archive: archiveOnly } }
  );
  return data;
}

export async function uploadInventionDocument(
  inventionId: string,
  file: File
): Promise<DocumentMetadata> {
  const formData = new FormData();
  formData.append("file", file);
  const { data } = await apiClient.post<DocumentMetadata>(
    `/inventions/${inventionId}/documents`,
    formData,
    {
      headers: { "Content-Type": "multipart/form-data" },
    }
  );
  return data;
}

export async function listInventionDocuments(
  inventionId: string
): Promise<DocumentListResponse> {
  const { data } = await apiClient.get<DocumentListResponse>(
    `/inventions/${inventionId}/documents`
  );
  return data;
}

export async function deleteDocument(documentId: string): Promise<{ message: string }> {
  const { data } = await apiClient.delete<{ message: string }>(`/documents/${documentId}`);
  return data;
}
