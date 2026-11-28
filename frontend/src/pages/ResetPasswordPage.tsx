import { FormEvent, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
} from "lucide-react";
import { resetPassword } from "../api/authApi";
import { extractApiErrorMessage } from "../api/client";
import { RateLimitBanner } from "../components/RateLimitBanner";
import { useAuth } from "../context/AuthContext";
import { useRateLimitCooldown } from "../hooks/useRateLimitCooldown";

function validatePasswordPolicy(pw: string): string | null {
  if (pw.length < 8) return "Password must be at least 8 characters long.";
  if (pw.length > 128) return "Password must be at most 128 characters long.";
  if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) {
    return "Password must include at least one letter and one number.";
  }
  return null;
}

export function ResetPasswordPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const initialQueryToken = searchParams.get("token")?.trim() ?? "";

  const [token, setToken] = useState(initialQueryToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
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

    const cleanedToken = token.trim();
    if (!cleanedToken || cleanedToken.length < 16) {
      setError("A valid password reset token (at least 16 characters) is required.");
      return;
    }

    const policyErr = validatePasswordPolicy(newPassword);
    if (policyErr) {
      setError(policyErr);
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await resetPassword({ token: cleanedToken, new_password: newPassword });
      cooldown.clearRateLimit();
      setToken("");
      setNewPassword("");
      setConfirmPassword("");
      setSuccessMessage(res.message);
    } catch (err) {
      if (!cooldown.handleApiError(err)) {
        setError(
          extractApiErrorMessage(
            err,
            "Password reset failed. The reset token may be invalid or expired."
          )
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="ipr-glass rounded-3xl p-8">
        <div className="flex items-center gap-2.5 text-[#6555D9]">
          <KeyRound className="h-5 w-5" />
          <h1 className="text-xl font-bold text-[#171526]">Reset Password</h1>
        </div>
        <p className="mt-1.5 text-sm text-slate-600">
          Set a new password using a valid single-use reset token.
        </p>

        {!initialQueryToken && !successMessage && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>
              No <code>?token=...</code> query parameter was detected in the URL. Paste your reset
              token below or{" "}
              <Link to="/forgot-password" className="font-semibold underline">
                request a new reset token
              </Link>
              .
            </span>
          </div>
        )}

        <RateLimitBanner
          message={cooldown.rateLimitMessage}
          remainingSeconds={cooldown.remainingSeconds}
        />

        {error && (
          <div
            role="alert"
            className="mt-4 space-y-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800"
          >
            <p>{error}</p>
            <p className="text-xs">
              Need a fresh token?{" "}
              <Link to="/forgot-password" className="font-semibold underline">
                Go to Forgot Password
              </Link>
            </p>
          </div>
        )}

        {successMessage ? (
          <div className="mt-5 space-y-4">
            <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
              <span>{successMessage} All active sessions have been revoked.</span>
            </div>
            <Link
              to="/login"
              className="flex w-full items-center justify-center rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Sign In with New Password
            </Link>
          </div>
        ) : (
          <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
            {!initialQueryToken && (
              <div>
                <label htmlFor="reset-token" className="block text-sm font-medium text-slate-700">
                  Reset Token
                </label>
                <input
                  id="reset-token"
                  type="text"
                  required
                  minLength={16}
                  maxLength={256}
                  autoComplete="off"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="Paste single-use reset token"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
            )}

            <div>
              <label htmlFor="reset-pw-new" className="block text-sm font-medium text-slate-700">
                New Password
              </label>
              <div className="relative mt-1">
                <input
                  id="reset-pw-new"
                  type={showNewPw ? "text" : "password"}
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:outline-none"
                />
                <button
                  type="button"
                  aria-label={showNewPw ? "Hide new password" : "Show new password"}
                  onClick={() => setShowNewPw((v) => !v)}
                  className="absolute right-2.5 top-2 text-slate-400 hover:text-slate-600"
                >
                  {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                8–128 characters with at least one letter and one number.
              </p>
            </div>

            <div>
              <label
                htmlFor="reset-pw-confirm"
                className="block text-sm font-medium text-slate-700"
              >
                Confirm New Password
              </label>
              <div className="relative mt-1">
                <input
                  id="reset-pw-confirm"
                  type={showConfirmPw ? "text" : "password"}
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:outline-none"
                />
                <button
                  type="button"
                  aria-label={showConfirmPw ? "Hide confirm password" : "Show confirm password"}
                  onClick={() => setShowConfirmPw((v) => !v)}
                  className="absolute right-2.5 top-2 text-slate-400 hover:text-slate-600"
                >
                  {showConfirmPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || cooldown.isCoolingDown}
              className="ipr-btn-gradient flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              {cooldown.isCoolingDown
                ? `Try again in ${cooldown.remainingSeconds}s`
                : "Reset Password"}
            </button>
          </form>
        )}

        <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-600">
          <Link
            to="/login"
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Sign In
          </Link>
          <Link
            to="/forgot-password"
            className="font-medium text-slate-700 hover:text-indigo-600"
          >
            Forgot password?
          </Link>
        </div>
      </div>
    </div>
  );
}
