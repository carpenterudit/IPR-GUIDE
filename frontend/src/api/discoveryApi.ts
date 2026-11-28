import {
  ProviderKey,
  SearchRunDetail,
  SearchRunListResponse,
  StandaloneSearchResponse,
} from "../types/api";
import { apiClient } from "./client";

export interface StandaloneSearchParams {
  q: string;
  providers?: ProviderKey[];
  limit?: number;
  page?: number;
}

export async function searchStandalonePriorArt(
  params: StandaloneSearchParams
): Promise<StandaloneSearchResponse> {
  const queryParams: Record<string, string | number> = {
    q: params.q,
    limit: params.limit ?? 20,
    page: params.page ?? 1,
  };
  if (params.providers && params.providers.length > 0) {
    queryParams.providers = params.providers.join(",");
  }
  const { data } = await apiClient.get<StandaloneSearchResponse>("/search", {
    params: queryParams,
  });
  return data;
}

export async function discoverPriorArt(
  inventionId: string,
  providers?: ProviderKey[]
): Promise<SearchRunDetail> {
  const { data } = await apiClient.post<SearchRunDetail>(
    `/inventions/${inventionId}/discover`,
    providers ? { providers } : {}
  );
  return data;
}

export async function listInventionSearchRuns(
  inventionId: string
): Promise<SearchRunListResponse> {
  const { data } = await apiClient.get<SearchRunListResponse>(
    `/inventions/${inventionId}/search-runs`
  );
  return data;
}

export async function getSearchRunDetail(runId: string): Promise<SearchRunDetail> {
  const { data } = await apiClient.get<SearchRunDetail>(`/search-runs/${runId}`);
  return data;
}
