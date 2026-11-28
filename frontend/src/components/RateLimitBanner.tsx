import { Clock, ShieldAlert } from "lucide-react";

interface RateLimitBannerProps {
  message: string | null;
  remainingSeconds: number | null;
}

export function RateLimitBanner({ message, remainingSeconds }: RateLimitBannerProps) {
  if (!message) {
    return null;
  }

  return (
    <div
      role="alert"
      aria-live="polite"
      className="mt-4 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-3 text-sm text-amber-950"
    >
      <div className="flex items-start gap-2.5">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div className="flex-1">
          <p className="font-medium">{message}</p>
          {remainingSeconds !== null && remainingSeconds > 0 && (
            <p className="mt-1 inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800">
              <Clock className="h-3.5 w-3.5" />
              Please wait {remainingSeconds}s before trying again.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
