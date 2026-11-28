import { FormEvent, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { CheckCircle2, Eye, EyeOff, Loader2, Lock } from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { AuthShowcaseHero } from "../components/AuthShowcaseHero";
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

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
      <div className="grid items-center gap-8 lg:grid-cols-12 lg:gap-12">
        <div className="order-2 lg:order-1 lg:col-span-7">
          <AuthShowcaseHero />
        </div>

        <div className="order-1 lg:order-2 lg:col-span-5">
          <div className="ipr-glass rounded-3xl p-7 sm:p-8">
            <div className="flex items-center gap-2.5 text-[#6555D9]">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#7775E8]/20 to-[#65D6E8]/20 text-[#6555D9]">
                <Lock className="h-4 w-4" />
              </span>
              <h1 className="text-xl font-bold text-[#171526]">
                {mode === "login" ? "Sign in to IPR Guide" : "Create your IPR Guide account"}
              </h1>
            </div>
            <p className="mt-1.5 text-sm text-slate-600">
              {mode === "login"
                ? "Access your invention drafts, uploaded documents, and preliminary research workspace."
                : "Register as an inventor, student, researcher, or startup."}
            </p>

            <div className="mt-5 grid grid-cols-2 rounded-xl bg-[#27264D]/5 p-1 text-sm font-semibold">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                  cooldown.clearRateLimit();
                }}
                className={`rounded-lg py-1.5 transition ${
                  mode === "login"
                    ? "bg-white text-[#27264D] shadow-sm"
                    : "text-slate-600 hover:text-[#27264D]"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                  cooldown.clearRateLimit();
                }}
                className={`rounded-lg py-1.5 transition ${
                  mode === "register"
                    ? "bg-white text-[#27264D] shadow-sm"
                    : "text-slate-600 hover:text-[#27264D]"
                }`}
              >
                Register
              </button>
            </div>

            {routeNotice && (
              <div className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50/90 px-3 py-2.5 text-sm text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                <span>{routeNotice}</span>
              </div>
            )}

            <RateLimitBanner
              message={cooldown.rateLimitMessage}
              remainingSeconds={cooldown.remainingSeconds}
            />

            {error && (
              <div
                role="alert"
                className="mt-4 rounded-xl border border-rose-200 bg-rose-50/95 px-3.5 py-2.5 text-sm text-rose-800"
              >
                {error}
              </div>
            )}

            <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label htmlFor="auth-name" className="block text-sm font-medium text-[#27264D]">
                      Full Name
                    </label>
                    <input
                      id="auth-name"
                      type="text"
                      required
                      minLength={2}
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      className="ipr-input mt-1 w-full rounded-xl px-3 py-2 text-sm"
                    />
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label htmlFor="auth-cat" className="block text-sm font-medium text-[#27264D]">
                        Role / Category
                      </label>
                      <select
                        id="auth-cat"
                        value={userCategory}
                        onChange={(e) => setUserCategory(e.target.value as UserCategory)}
                        className="ipr-input mt-1 w-full rounded-xl px-3 py-2 text-sm"
                      >
                        <option value="student">Student</option>
                        <option value="inventor">Inventor</option>
                        <option value="researcher">Researcher</option>
                        <option value="startup">Startup</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="auth-org" className="block text-sm font-medium text-[#27264D]">
                        Organization
                      </label>
                      <input
                        id="auth-org"
                        type="text"
                        value={organization}
                        onChange={(e) => setOrganization(e.target.value)}
                        className="ipr-input mt-1 w-full rounded-xl px-3 py-2 text-sm"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label htmlFor="auth-email" className="block text-sm font-medium text-[#27264D]">
                  Email Address
                </label>
                <input
                  id="auth-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="ipr-input mt-1 w-full rounded-xl px-3 py-2 text-sm"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label htmlFor="auth-password" className="block text-sm font-medium text-[#27264D]">
                    Password
                  </label>
                  {mode === "login" && (
                    <Link
                      to="/forgot-password"
                      className="text-xs font-semibold text-[#6555D9] hover:text-[#478BFA]"
                    >
                      Forgot password?
                    </Link>
                  )}
                </div>
                <div className="relative mt-1">
                  <input
                    id="auth-password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={8}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="ipr-input w-full rounded-xl py-2 pl-3 pr-10 text-sm"
                  />
                  <button
                    type="button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-2.5 top-2.5 text-slate-400 hover:text-[#6555D9]"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {mode === "register" && (
                  <p className="mt-1 text-xs text-slate-500">
                    Minimum 8 characters with at least one letter and one number.
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={submitting || cooldown.isCoolingDown}
                className="ipr-btn-gradient flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-50"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {cooldown.isCoolingDown
                  ? `Try again in ${cooldown.remainingSeconds}s`
                  : mode === "login"
                  ? "Sign In"
                  : "Create Account"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
