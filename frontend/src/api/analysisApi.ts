import {
  AnalysisDetail,
  AnalysisListResponse,
  ExtractedFeature,
  PipelineHistoryListResponse,
  PipelineRetryResponse,
  PipelineStartRequest,
  PipelineStartResponse,
  PipelineStatusResponse,
} from "../types/api";
import { apiClient } from "./client";

export async function analyzeInvention(
  inventionId: string,
  forceRerun = false
): Promise<AnalysisDetail> {
  const { data } = await apiClient.post<AnalysisDetail>(
    `/inventions/${inventionId}/analyze`,
    { force_rerun: forceRerun }
  );
  return data;
}

export async function listInventionAnalyses(
  inventionId: string
): Promise<AnalysisListResponse> {
  const { data } = await apiClient.get<AnalysisListResponse>(
    `/inventions/${inventionId}/analyses`
  );
  return data;
}

export async function getAnalysisDetail(analysisId: string): Promise<AnalysisDetail> {
  const { data } = await apiClient.get<AnalysisDetail>(`/analyses/${analysisId}`);
  return data;
}

export async function getAnalysisFeatures(
  analysisId: string
): Promise<{ analysis_id: string; items: ExtractedFeature[]; total: number }> {
  const { data } = await apiClient.get<{
    analysis_id: string;
    items: ExtractedFeature[];
    total: number;
  }>(`/analyses/${analysisId}/features`);
  return data;
}

export async function startAnalysisPipeline(
  payload: PipelineStartRequest
): Promise<PipelineStartResponse> {
  const { data } = await apiClient.post<PipelineStartResponse>("/analyses", payload);
  return data;
}

export interface ListAnalysisHistoryParams {
  invention_id?: string;
  status?: string;
  all_users?: boolean;
  user_id?: string;
  limit?: number;
  offset?: number;
}

export async function listAnalysisHistory(
  params: ListAnalysisHistoryParams = {}
): Promise<PipelineHistoryListResponse> {
  const { data } = await apiClient.get<PipelineHistoryListResponse>("/analyses", {
    params,
  });
  return data;
}

export async function getAnalysisPipelineStatus(
  analysisId: string
): Promise<PipelineStatusResponse> {
  const { data } = await apiClient.get<PipelineStatusResponse>(
    `/analyses/${analysisId}/status`
  );
  return data;
}

export async function retryAnalysisPipeline(
  analysisId: string
): Promise<PipelineRetryResponse> {
  const { data } = await apiClient.post<PipelineRetryResponse>(
    `/analyses/${analysisId}/retry`
  );
  return data;
}
