import { FormEvent, useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, Eye, EyeOff, Loader2 } from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { AuthStudioShell } from "../components/auth/AuthStudioShell";
import { RateLimitBanner } from "../components/RateLimitBanner";
import { useAuth } from "../context/AuthContext";
import { useRateLimitCooldown } from "../hooks/useRateLimitCooldown";
import { UserCategory } from "../types/api";

export function AuthPage({ initialMode = "login" }: { initialMode?: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const routeNotice = (location.state as { notice?: string } | null)?.notice ?? null;

  const [mode, setMode] = useState<"login" | "register">(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [userCategory, setUserCategory] = useState<UserCategory>("student");
  const [organization, setOrganization] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cooldown = useRateLimitCooldown();

  useEffect(() => {
    setMode(initialMode);
    setError(null);
  }, [initialMode]);

  if (user) {
    return <Navigate to="/inventions" replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login({ email: email.trim(), password });
      } else {
        await register({
          name: name.trim(),
          email: email.trim(),
          password,
          user_category: userCategory,
          organization: organization.trim() || undefined,
        });
      }
      cooldown.clearRateLimit();
      navigate("/inventions", { replace: true });
    } catch (err) {
      if (!cooldown.handleApiError(err)) {
        setError(extractApiErrorMessage(err, "Authentication failed."));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const switchMode = (nextMode: "login" | "register") => {
    setMode(nextMode);
    setError(null);
    cooldown.clearRateLimit();
  };

  return (
    <AuthStudioShell>
      <div>
        <h1 className="text-[28px] font-semibold leading-tight tracking-[-0.025em] text-[#F5F5F5] sm:text-[31px]">
          {mode === "login" ? "Welcome back." : "Create account"}
        </h1>
        <p className="mt-1.5 text-[14px] text-[#A3A3A3]">
          {mode === "login"
            ? "Sign in to your research workspace."
            : "Register as an inventor, student, researcher, or startup."}
        </p>

        {routeNotice && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-200">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
            <span>{routeNotice}</span>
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
            className="mt-4 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
          >
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label
                  htmlFor="auth-name"
                  className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
                >
                  Full Name
                </label>
                <input
                  id="auth-name"
                  type="text"
                  required
                  minLength={2}
                  autoComplete="name"
                  placeholder="Dr. Ada Lovelace"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="ipr-auth-input px-4"
                />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="auth-cat"
                    className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
                  >
                    Role / Category
                  </label>
                  <select
                    id="auth-cat"
                    value={userCategory}
                    onChange={(e) => setUserCategory(e.target.value as UserCategory)}
                    className="ipr-auth-input ipr-auth-select px-3.5"
                  >
                    <option value="student">Student</option>
                    <option value="inventor">Inventor</option>
                    <option value="researcher">Researcher</option>
                    <option value="startup">Startup</option>
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="auth-org"
                    className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
                  >
                    Organization
                  </label>
                  <input
                    id="auth-org"
                    type="text"
                    autoComplete="organization"
                    placeholder="Institution or lab"
                    value={organization}
                    onChange={(e) => setOrganization(e.target.value)}
                    className="ipr-auth-input px-4"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label
              htmlFor="auth-email"
              className="mb-1.5 block text-[13px] font-medium text-[#E5E5E5]"
            >
              Email address
            </label>
            <input
              id="auth-email"
              type="email"
              required
              autoComplete="email"
              placeholder="name@institution.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="ipr-auth-input px-4"
            />
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <label
                htmlFor="auth-password"
                className="block text-[13px] font-medium text-[#E5E5E5]"
              >
                Password
              </label>
              {mode === "login" && (
                <Link
                  to="/forgot-password"
                  className="text-[12.5px] font-normal text-[#A3A3A3] transition hover:text-[#F5F5F5]"
                >
                  Forgot password?
                </Link>
              )}
            </div>
            <div className="relative">
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                placeholder={mode === "login" ? "Enter your password" : "Create a strong password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="ipr-auth-input pl-4 pr-11"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute inset-y-0 right-0 flex items-center pr-3.5 text-[#737373] transition hover:text-[#F5F5F5]"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {mode === "register" && (
              <p className="mt-1.5 text-[12px] text-[#737373]">
                Minimum 8 characters with at least one letter and one number.
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={submitting || cooldown.isCoolingDown}
            className="ipr-auth-btn-primary group mt-2 flex w-full items-center justify-center gap-2 px-4 text-[15px] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>
              {cooldown.isCoolingDown
                ? `Try again in ${cooldown.remainingSeconds}s`
                : mode === "login"
                ? "Sign in"
                : "Create Account"}
            </span>
            {!submitting && !cooldown.isCoolingDown && (
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            )}
          </button>
        </form>

        <div className="mt-6 text-center text-[13px] text-[#A3A3A3]">
          {mode === "login" ? (
            <>
              Don&apos;t have an account?{" "}
              <button
                type="button"
                onClick={() => switchMode("register")}
                className="font-semibold text-[#F5F5F5] transition hover:underline"
              >
                Create an account
              </button>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="font-semibold text-[#F5F5F5] transition hover:underline"
              >
                Sign in
              </button>
            </>
          )}
        </div>
      </div>
    </AuthStudioShell>
  );
}
