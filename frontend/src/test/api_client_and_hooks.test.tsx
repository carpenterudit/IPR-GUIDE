import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  API_BASE_URL,
  extractApiErrorMessage,
  extractRateLimitInfo,
  getAccessToken,
  setAccessToken,
} from "../api/client";
import { useRateLimitCooldown } from "../hooks/useRateLimitCooldown";
import { makeAxiosError } from "./mocks/fixtures";

describe("API Client Helpers & Rate-Limit Hook (M2 & M9.3)", () => {
  it("defaults API_BASE_URL cleanly to /api/v1 when VITE_API_BASE_URL is unset", () => {
    expect(API_BASE_URL).toBe("/api/v1");
  });

  it("manages in-memory access tokens without localStorage persistence", () => {
    expect(getAccessToken()).toBeNull();
    setAccessToken("jwt-token-xyz");
    expect(getAccessToken()).toBe("jwt-token-xyz");
    setAccessToken(null);
    expect(getAccessToken()).toBeNull();
  });

  it("extracts HTTP 429 Retry-After headers and details strictly without fabricating durations", () => {
    const headerErr = makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Slow down.", {
      retryAfterHeader: "12.4",
    });
    expect(extractRateLimitInfo(headerErr)).toEqual({
      isRateLimited: true,
      retryAfterSeconds: 13,
      message: "Slow down.",
    });

    const detailErr = makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Account limited.", {
      details: { retry_after_seconds: 25 },
    });
    expect(extractRateLimitInfo(detailErr)).toEqual({
      isRateLimited: true,
      retryAfterSeconds: 25,
      message: "Account limited.",
    });

    const nonRateErr = makeAxiosError(400, "BAD_REQUEST", "Invalid field.");
    expect(extractRateLimitInfo(nonRateErr)).toEqual({
      isRateLimited: false,
      retryAfterSeconds: null,
      message: "",
    });
  });

  it("formats API and generic errors predictably", () => {
    const err429 = makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Rate limit.", {
      retryAfterHeader: "9",
    });
    expect(extractApiErrorMessage(err429)).toBe("Rate limit. Try again in 9s.");
    expect(extractApiErrorMessage(new Error("Network down"))).toBe("Network down");
    expect(extractApiErrorMessage("unknown", "Fallback msg")).toBe("Fallback msg");
  });

  it("counts down and clears rate-limit cooldown state cleanly", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useRateLimitCooldown());

    expect(result.current.isCoolingDown).toBe(false);
    expect(result.current.handleApiError(new Error("not 429"))).toBe(false);

    act(() => {
      const handled = result.current.handleApiError(
        makeAxiosError(429, "RATE_LIMIT_EXCEEDED", "Wait.", { retryAfterHeader: "2" })
      );
      expect(handled).toBe(true);
    });

    expect(result.current.isCoolingDown).toBe(true);
    expect(result.current.remainingSeconds).toBe(2);

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(result.current.remainingSeconds).toBe(1);

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(result.current.isCoolingDown).toBe(false);
    expect(result.current.remainingSeconds).toBeNull();

    act(() => {
      result.current.clearRateLimit();
    });
    expect(result.current.isRateLimited).toBe(false);
  });
});
