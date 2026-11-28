import { useCallback, useEffect, useState } from "react";
import { extractRateLimitInfo } from "../api/client";

export interface RateLimitCooldownState {
  isCoolingDown: boolean;
  isRateLimited: boolean;
  remainingSeconds: number | null;
  rateLimitMessage: string | null;
  handleApiError: (err: unknown) => boolean;
  clearRateLimit: () => void;
}

/**
 * Tracks HTTP 429 rate-limit responses and counts down per second only when the
 * server supplies Retry-After / retry_after_seconds. Never fabricates durations.
 */
export function useRateLimitCooldown(): RateLimitCooldownState {
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [rateLimitMessage, setRateLimitMessage] = useState<string | null>(null);

  useEffect(() => {
    if (remainingSeconds === null || remainingSeconds <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev === null || prev <= 1) {
          return null;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [remainingSeconds !== null && remainingSeconds > 0]);

  const handleApiError = useCallback((err: unknown): boolean => {
    const info = extractRateLimitInfo(err);
    if (!info.isRateLimited) {
      return false;
    }
    setRateLimitMessage(info.message);
    if (info.retryAfterSeconds !== null && info.retryAfterSeconds > 0) {
      setRemainingSeconds(info.retryAfterSeconds);
    } else {
      setRemainingSeconds(null);
    }
    return true;
  }, []);

  const clearRateLimit = useCallback(() => {
    setRemainingSeconds(null);
    setRateLimitMessage(null);
  }, []);

  return {
    isCoolingDown: remainingSeconds !== null && remainingSeconds > 0,
    isRateLimited: rateLimitMessage !== null,
    remainingSeconds,
    rateLimitMessage,
    handleApiError,
    clearRateLimit,
  };
}
