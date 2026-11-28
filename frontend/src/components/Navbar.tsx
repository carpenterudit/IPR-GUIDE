import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Activity,
  BookOpen,
  FilePlus2,
  FileText,
  FolderKanban,
  LifeBuoy,
  LogOut,
  Menu,
  Search,
  ShieldCheck,
  User,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { BrandLogo } from "./BrandLogo";

export function Navbar() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinkClass = (active: boolean) =>
    `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-150 ${
      active
        ? "bg-gradient-to-r from-[#7775E8] to-[#478BFA] text-white shadow-[0_8px_20px_-6px_rgba(101,214,232,0.5)]"
        : "text-indigo-100/80 hover:bg-white/10 hover:text-white"
    }`;

  if (!user) {
    return (
      <header className="sticky top-0 z-40 px-4 pt-3 sm:px-6">
        <div className="ipr-glass mx-auto flex max-w-6xl items-center justify-between gap-4 rounded-2xl px-4 py-2.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2">
            <BrandLogo variant="light" />
          </Link>

          <div className="flex items-center gap-2.5">
            <Link
              to="/forgot-password"
              className="hidden rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-white/70 hover:text-[#27264D] sm:inline-flex"
            >
              Reset Password
            </Link>
            <Link
              to="/login"
              className="ipr-btn-gradient rounded-xl px-4 py-2 text-sm font-semibold"
            >
              Sign In
            </Link>
          </div>
        </div>
      </header>
    );
  }

  return (
    <>
      {/* Mobile Top Bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#7775E8]/15 bg-[#25234A]/95 px-4 py-3 text-white backdrop-blur-md lg:hidden">
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label="Toggle navigation menu"
          aria-expanded={mobileOpen}
          className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-white/15 bg-white/10 text-white hover:bg-white/20"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>

        <Link to="/" onClick={() => setMobileOpen(false)}>
          <BrandLogo variant="dark" compact />
        </Link>

        <Link
          to="/profile"
          onClick={() => setMobileOpen(false)}
          className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-white/15 bg-white/10 text-indigo-100 hover:bg-white/20"
          aria-label="Open profile"
        >
          <User className="h-4 w-4" />
        </Link>
      </header>

      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          aria-hidden="true"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-[#171526]/55 backdrop-blur-xs lg:hidden"
        />
      )}

      {/* Left Vertical Deep Indigo Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-white/10 bg-[#25234A] text-white shadow-2xl transition-transform duration-200 lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <Link to="/" onClick={() => setMobileOpen(false)}>
            <BrandLogo variant="dark" />
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="rounded-lg p-1 text-indigo-200 hover:bg-white/10 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav
          aria-label="Primary navigation"
          className="flex-1 space-y-1 overflow-y-auto px-3.5 py-4"
        >
          <Link
            to="/inventions"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(
              location.pathname === "/" || location.pathname === "/inventions"
            )}
          >
            <FolderKanban className="h-4 w-4 shrink-0" />
            Inventions
          </Link>
          <Link
            to="/inventions/new"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname === "/inventions/new")}
          >
            <FilePlus2 className="h-4 w-4 shrink-0" />
            New Invention
          </Link>
          <Link
            to="/analyses"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/analyses"))}
          >
            <Activity className="h-4 w-4 shrink-0" />
            Analyses
          </Link>
          <Link
            to="/search"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/search"))}
          >
            <Search className="h-4 w-4 shrink-0" />
            Patent Search
          </Link>
          <Link
            to="/reports"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/reports"))}
          >
            <FileText className="h-4 w-4 shrink-0" />
            My Reports
          </Link>
          <Link
            to="/learn"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/learn"))}
          >
            <BookOpen className="h-4 w-4 shrink-0" />
            Learn IPR
          </Link>
          <Link
            to="/support"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/support"))}
          >
            <LifeBuoy className="h-4 w-4 shrink-0" />
            Support
          </Link>
          <Link
            to="/profile"
            onClick={() => setMobileOpen(false)}
            className={navLinkClass(location.pathname.startsWith("/profile"))}
          >
            <User className="h-4 w-4 shrink-0" />
            Profile
          </Link>
          {user.role === "admin" && (
            <Link
              to="/admin"
              onClick={() => setMobileOpen(false)}
              className={navLinkClass(location.pathname.startsWith("/admin"))}
            >
              <ShieldCheck className="h-4 w-4 shrink-0" />
              Admin
            </Link>
          )}
        </nav>

        <div className="border-t border-white/10 p-4 space-y-2.5 bg-[#1F1D3F]/70">
          <Link
            to="/profile"
            onClick={() => setMobileOpen(false)}
            className="flex items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm text-indigo-100 transition hover:bg-white/10"
          >
            <span className="flex min-w-0 items-center gap-2">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-[#7775E8] to-[#65D6E8] text-xs font-bold text-white">
                {user.name.slice(0, 1).toUpperCase()}
              </span>
              <span className="truncate font-medium text-white">{user.name}</span>
            </span>
            <span className="shrink-0 rounded-md bg-white/15 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#65D6E8]">
              {user.role}
            </span>
          </Link>

          <button
            type="button"
            onClick={() => void logout()}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-sm font-medium text-indigo-100 transition hover:bg-rose-500/20 hover:border-rose-400/40 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </div>
      </aside>
    </>
  );
}
