import { FormEvent, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, CheckCircle2, Info, Loader2 } from "lucide-react";
import { forgotPassword } from "../api/authApi";
import { extractApiErrorMessage } from "../api/client";
import { AuthStudioShell } from "../components/auth/AuthStudioShell";
import { RateLimitBanner } from "../components/RateLimitBanner";
import { useAuth } from "../context/AuthContext";
import { useRateLimitCooldown } from "../hooks/useRateLimitCooldown";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function ForgotPasswordPage() {
  const { user } = useAuth();
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const cooldown = useRateLimitCooldown();

  if (user) {
    return <Navigate to="/inventions" replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMessage(null);

    const trimmed = email.trim();
    if (!EMAIL_RE.test(trimmed)) {
      setError("Please enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await forgotPassword({ email: trimmed });
      cooldown.clearRateLimit();
      setSuccessMessage(res.message);
    } catch (err) {
      if (!cooldown.handleApiError(err)) {
        setError(extractApiErrorMessage(err, "Unable to process password reset request."));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthStudioShell>
      <div>
        <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.025em] text-[#F5F5F5] sm:text-[31px]">
          Forgot Password
        </h1>
        <p className="mt-1.5 text-[14px] text-[#A3A3A3]">
          Enter your registered email address to request a single-use password reset token.
        </p>

        <RateLimitBanner
          message={cooldown.rateLimitMessage}
          remainingSeconds={cooldown.remainingSeconds}
          variant="dark"
        />

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        {successMessage && (
          <div className="mt-4 space-y-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-3 text-sm text-emerald-100">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>{successMessage}</span>
            </div>
            <div className="flex items-start gap-2 rounded-lg border border-white/10 bg-white/[0.04] p-2.5 text-xs text-[#A3A3A3]">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#F5C27A]" />
              <span>
                When SMTP email delivery is configured, check your inbox for the reset link. In
                offline environments without SMTP, open an issued{" "}
                <code className="text-[#F5F5F5]">?token=...</code> link on{" "}
                <Link to="/reset-password" className="font-medium text-[#F5F5F5] hover:underline">
                  Reset Password
                </Link>{" "}
                to complete recovery.
              </span>
            </div>
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="forgot-email"
              className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
            >
              Email address
            </label>
            <input
              id="forgot-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@institution.edu"
              className="ipr-auth-input px-4"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || cooldown.isCoolingDown}
            className="ipr-auth-btn-primary group flex w-full items-center justify-center gap-2 px-4 text-[15px] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>
              {cooldown.isCoolingDown
                ? `Try again in ${cooldown.remainingSeconds}s`
                : "Send Reset Request"}
            </span>
            {!submitting && !cooldown.isCoolingDown && (
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            )}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-4 text-xs text-[#A3A3A3]">
          <Link
            to="/login"
            className="inline-flex items-center gap-1.5 font-medium text-[#F5F5F5] transition hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Sign In
          </Link>
          <Link to="/reset-password" className="text-[#A3A3A3] transition hover:text-[#F5F5F5]">
            Have a reset token?
          </Link>
        </div>
      </div>
    </AuthStudioShell>
  );
}
