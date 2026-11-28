import { FormEvent, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Info, Loader2, Mail } from "lucide-react";
import { forgotPassword } from "../api/authApi";
import { extractApiErrorMessage } from "../api/client";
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
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="ipr-glass rounded-3xl p-8">
        <div className="flex items-center gap-2.5 text-[#6555D9]">
          <Mail className="h-5 w-5" />
          <h1 className="text-xl font-bold text-[#171526]">Forgot Password</h1>
        </div>
        <p className="mt-1.5 text-sm text-slate-600">
          Enter your registered email address to request a single-use password reset token.
        </p>

        <RateLimitBanner
          message={cooldown.rateLimitMessage}
          remainingSeconds={cooldown.remainingSeconds}
        />

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-sm text-rose-800"
          >
            {error}
          </div>
        )}

        {successMessage && (
          <div className="mt-4 space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-900">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
              <span>{successMessage}</span>
            </div>
            <div className="flex items-start gap-2 rounded border border-emerald-200 bg-white/70 p-2.5 text-xs text-slate-700">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-600" />
              <span>
                When SMTP email delivery is configured, check your inbox for the reset link. In
                offline environments without SMTP, open an issued <code>?token=...</code> link on{" "}
                <Link to="/reset-password" className="font-medium text-indigo-600 hover:underline">
                  Reset Password
                </Link>{" "}
                to complete recovery.
              </span>
            </div>
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
          <div>
            <label htmlFor="forgot-email" className="block text-sm font-medium text-slate-700">
              Email Address
            </label>
            <input
              id="forgot-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.edu"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting || cooldown.isCoolingDown}
            className="ipr-btn-gradient flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            {cooldown.isCoolingDown
              ? `Try again in ${cooldown.remainingSeconds}s`
              : "Send Reset Request"}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-600">
          <Link
            to="/login"
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Sign In
          </Link>
          <Link to="/reset-password" className="font-medium text-slate-700 hover:text-indigo-600">
            Have a reset token?
          </Link>
        </div>
      </div>
    </div>
  );
}
