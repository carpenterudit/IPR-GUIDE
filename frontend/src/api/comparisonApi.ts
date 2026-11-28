import { apiClient } from "./client";
import {
  CompareRequest,
  CompareRunResponse,
  ComparisonDetail,
  ComparisonListResponse,
  GapListResponse,
  RecommendationListResponse,
} from "../types/api";

export async function compareInvention(
  inventionId: string,
  payload: CompareRequest = {}
): Promise<CompareRunResponse> {
  const { data } = await apiClient.post<CompareRunResponse>(
    `/inventions/${inventionId}/compare`,
    payload
  );
  return data;
}

export async function listInventionComparisons(
  inventionId: string
): Promise<ComparisonListResponse> {
  const { data } = await apiClient.get<ComparisonListResponse>(
    `/inventions/${inventionId}/comparisons`
  );
  return data;
}

export async function getComparisonDetail(
  comparisonId: string
): Promise<ComparisonDetail> {
  const { data } = await apiClient.get<ComparisonDetail>(
    `/comparisons/${comparisonId}`
  );
  return data;
}

export async function listInventionGaps(
  inventionId: string
): Promise<GapListResponse> {
  const { data } = await apiClient.get<GapListResponse>(
    `/inventions/${inventionId}/gaps`
  );
  return data;
}

export async function listInventionRecommendations(
  inventionId: string
): Promise<RecommendationListResponse> {
  const { data } = await apiClient.get<RecommendationListResponse>(
    `/inventions/${inventionId}/recommendations`
  );
  return data;
}
