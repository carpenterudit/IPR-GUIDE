import { Clock, ShieldAlert } from "lucide-react";

interface RateLimitBannerProps {
  message: string | null;
  remainingSeconds: number | null;
  variant?: "light" | "dark";
}

export function RateLimitBanner({
  message,
  remainingSeconds,
  variant = "dark",
}: RateLimitBannerProps) {
  if (!message) {
    return null;
  }

  const containerClass =
    variant === "dark"
      ? "mt-4 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-3 text-sm text-amber-100"
      : "mt-4 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-3 text-sm text-amber-950";

  const iconClass =
    variant === "dark"
      ? "mt-0.5 h-4 w-4 shrink-0 text-[#F5C27A]"
      : "mt-0.5 h-4 w-4 shrink-0 text-amber-700";

  const subtextClass =
    variant === "dark"
      ? "mt-1 inline-flex items-center gap-1.5 text-xs font-medium text-[#F5C27A]"
      : "mt-1 inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800";

  return (
    <div role="alert" aria-live="polite" className={containerClass}>
      <div className="flex items-start gap-2.5">
        <ShieldAlert className={iconClass} />
        <div className="flex-1">
          <p className="font-medium">{message}</p>
          {remainingSeconds !== null && remainingSeconds > 0 && (
            <p className={subtextClass}>
              <Clock className="h-3.5 w-3.5" />
              Please wait {remainingSeconds}s before trying again.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
