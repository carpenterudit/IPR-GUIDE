import { FormEvent, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
} from "lucide-react";
import { resetPassword } from "../api/authApi";
import { extractApiErrorMessage } from "../api/client";
import { AuthStudioShell } from "../components/auth/AuthStudioShell";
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
    <AuthStudioShell>
      <div>
        <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.025em] text-[#F5F5F5] sm:text-[31px]">
          Reset Password
        </h1>
        <p className="mt-1.5 text-[14px] text-[#A3A3A3]">
          Set a new password using a valid single-use reset token.
        </p>

        {!initialQueryToken && !successMessage && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-100">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#F5C27A]" />
            <span>
              No <code className="text-[#F5F5F5]">?token=...</code> query parameter was detected in
              the URL. Paste your reset token below or{" "}
              <Link to="/forgot-password" className="font-semibold text-[#F5F5F5] underline">
                request a new reset token
              </Link>
              .
            </span>
          </div>
        )}

        <RateLimitBanner
          message={cooldown.rateLimitMessage}
          remainingSeconds={cooldown.remainingSeconds}
          variant="dark"
        />

        {error && (
          <div
            role="alert"
            className="mt-4 space-y-1.5 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            <p>{error}</p>
            <p className="text-xs text-rose-200/80">
              Need a fresh token?{" "}
              <Link to="/forgot-password" className="font-semibold text-[#F5F5F5] underline">
                Go to Forgot Password
              </Link>
            </p>
          </div>
        )}

        {successMessage ? (
          <div className="mt-5 space-y-4">
            <div className="flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-3 text-sm text-emerald-100">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>{successMessage} All active sessions have been revoked.</span>
            </div>
            <Link
              to="/login"
              className="ipr-auth-btn-primary group flex w-full items-center justify-center gap-2 px-4 text-[15px]"
            >
              <span>Sign In with New Password</span>
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            </Link>
          </div>
        ) : (
          <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
            {!initialQueryToken && (
              <div>
                <label
                  htmlFor="reset-token"
                  className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
                >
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
                  className="ipr-auth-input px-4"
                />
              </div>
            )}

            <div>
              <label
                htmlFor="reset-pw-new"
                className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
              >
                New Password
              </label>
              <div className="relative">
                <input
                  id="reset-pw-new"
                  type={showNewPw ? "text" : "password"}
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  placeholder="Enter a new password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="ipr-auth-input pl-4 pr-11"
                />
                <button
                  type="button"
                  aria-label={showNewPw ? "Hide new password" : "Show new password"}
                  onClick={() => setShowNewPw((v) => !v)}
                  className="absolute inset-y-0 right-0 flex items-center pr-3.5 text-[#737373] transition hover:text-[#F5F5F5]"
                >
                  {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <p className="mt-1.5 text-[12px] text-[#737373]">
                8–128 characters with at least one letter and one number.
              </p>
            </div>

            <div>
              <label
                htmlFor="reset-pw-confirm"
                className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
              >
                Confirm New Password
              </label>
              <div className="relative">
                <input
                  id="reset-pw-confirm"
                  type={showConfirmPw ? "text" : "password"}
                  required
                  minLength={8}
                  maxLength={128}
                  autoComplete="new-password"
                  placeholder="Re-enter your new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="ipr-auth-input pl-4 pr-11"
                />
                <button
                  type="button"
                  aria-label={showConfirmPw ? "Hide confirm password" : "Show confirm password"}
                  onClick={() => setShowConfirmPw((v) => !v)}
                  className="absolute inset-y-0 right-0 flex items-center pr-3.5 text-[#737373] transition hover:text-[#F5F5F5]"
                >
                  {showConfirmPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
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
                  : "Reset Password"}
              </span>
              {!submitting && !cooldown.isCoolingDown && (
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
              )}
            </button>
          </form>
        )}

        <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-4 text-xs text-[#A3A3A3]">
          <Link
            to="/login"
            className="inline-flex items-center gap-1.5 font-medium text-[#F5F5F5] transition hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Sign In
          </Link>
          <Link
            to="/forgot-password"
            className="text-[#A3A3A3] transition hover:text-[#F5F5F5]"
          >
            Forgot password?
          </Link>
        </div>
      </div>
    </AuthStudioShell>
  );
}
