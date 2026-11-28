import { apiClient } from "./client";
import {
  GenerateReportPayload,
  GlobalReportListResponse,
  ReportDeleteResponse,
  ReportListResponse,
  ReportMetadata,
} from "../types/api";

export interface ListMyReportsParams {
  inventionId?: string;
  q?: string;
  limit?: number;
  offset?: number;
}

export async function listMyReports(
  params: ListMyReportsParams = {}
): Promise<GlobalReportListResponse> {
  const query: Record<string, string | number> = {
    limit: params.limit ?? 15,
    offset: params.offset ?? 0,
  };
  if (params.inventionId) query.invention_id = params.inventionId;
  if (params.q && params.q.trim()) query.q = params.q.trim();
  const { data } = await apiClient.get<GlobalReportListResponse>("/reports", {
    params: query,
  });
  return data;
}

export async function generateInventionReport(
  inventionId: string,
  payload: GenerateReportPayload = {}
): Promise<ReportMetadata> {
  const { data } = await apiClient.post<ReportMetadata>(
    `/inventions/${inventionId}/reports`,
    payload
  );
  return data;
}

export async function listInventionReports(
  inventionId: string
): Promise<ReportListResponse> {
  const { data } = await apiClient.get<ReportListResponse>(
    `/inventions/${inventionId}/reports`
  );
  return data;
}

export async function getReportMetadata(reportId: string): Promise<ReportMetadata> {
  const { data } = await apiClient.get<ReportMetadata>(`/reports/${reportId}`);
  return data;
}

export async function downloadReportPdf(
  reportId: string,
  fallbackFilename: string
): Promise<void> {
  const response = await apiClient.get<Blob>(`/reports/${reportId}/download`, {
    responseType: "blob",
  });
  const blobUrl = URL.createObjectURL(
    new Blob([response.data], { type: "application/pdf" })
  );
  try {
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = fallbackFilename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(blobUrl);
  }
}

export async function deleteReport(reportId: string): Promise<ReportDeleteResponse> {
  const { data } = await apiClient.delete<ReportDeleteResponse>(`/reports/${reportId}`);
  return data;
}
