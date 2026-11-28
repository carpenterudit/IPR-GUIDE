import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { ApiErrorEnvelope, AuthTokenResponse } from "../types/api";

const rawApiBase = (import.meta.env.VITE_API_BASE_URL ?? "").trim().replace(/\/+$/, "");

export const API_BASE_URL = rawApiBase
  ? rawApiBase.endsWith("/api/v1")
    ? rawApiBase
    : `${rawApiBase}/api/v1`
  : "/api/v1";

let inMemoryAccessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (inMemoryAccessToken && config.headers) {
    config.headers.Authorization = `Bearer ${inMemoryAccessToken}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorEnvelope>) => {
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;

    const url = originalRequest?.url ?? "";
    const isAuthLifecycleCall =
      url.includes("/auth/login") ||
      url.includes("/auth/register") ||
      url.includes("/auth/refresh") ||
      url.includes("/auth/logout") ||
      url.includes("/auth/forgot-password") ||
      url.includes("/auth/reset-password") ||
      url.includes("/users/me/change-password");

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthLifecycleCall
    ) {
      originalRequest._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post<AuthTokenResponse>(`${API_BASE_URL}/auth/refresh`, null, {
              withCredentials: true,
            })
            .then((res) => {
              setAccessToken(res.data.access_token);
              return res.data.access_token;
            })
            .catch(() => {
              setAccessToken(null);
              return null;
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const newToken = await refreshPromise;
        if (newToken && originalRequest.headers) {
          originalRequest.headers.Authorization = `Bearer ${newToken}`;
          return apiClient(originalRequest);
        }
      } catch {
        setAccessToken(null);
      }
    }

    return Promise.reject(error);
  }
);

export interface RateLimitErrorInfo {
  isRateLimited: boolean;
  retryAfterSeconds: number | null;
  message: string;
}

export function extractRateLimitInfo(err: unknown): RateLimitErrorInfo {
  if (axios.isAxiosError<ApiErrorEnvelope>(err) && err.response?.status === 429) {
    const rawHeader = err.response.headers?.["retry-after"];
    const headerNum = rawHeader !== undefined ? Number(rawHeader) : NaN;
    const rawDetail = (err.response.data?.error?.details as Record<string, unknown> | undefined)
      ?.retry_after_seconds;
    const detailNum = typeof rawDetail === "number" ? rawDetail : Number(rawDetail);

    let retryAfterSeconds: number | null = null;
    if (Number.isFinite(headerNum) && headerNum > 0) {
      retryAfterSeconds = Math.ceil(headerNum);
    } else if (Number.isFinite(detailNum) && detailNum > 0) {
      retryAfterSeconds = Math.ceil(detailNum);
    }

    return {
      isRateLimited: true,
      retryAfterSeconds,
      message:
        err.response.data?.error?.message ??
        "Too many authentication attempts. Please try again later.",
    };
  }
  return {
    isRateLimited: false,
    retryAfterSeconds: null,
    message: "",
  };
}

export function extractApiErrorMessage(err: unknown, fallback = "Request failed."): string {
  if (axios.isAxiosError<ApiErrorEnvelope>(err)) {
    const payload = err.response?.data?.error;
    if (err.response?.status === 429) {
      const retryAfter = err.response.headers?.["retry-after"];
      return retryAfter
        ? `${payload?.message ?? "Too many requests."} Try again in ${retryAfter}s.`
        : payload?.message ?? "Too many requests. Please try again later.";
    }
    if (payload?.message) {
      return payload.message;
    }
    if (err.message) {
      return err.message;
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}
