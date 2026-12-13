import { useState } from "react";
import {
  Activity,
  BookOpen,
  FilePlus2,
  FileText,
  FolderKanban,
  LifeBuoy,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  ShieldCheck,
  UserCircle,
  X,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { BrandLogo } from "./BrandLogo";

interface NavbarProps {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}

export function Navbar({ collapsed = false, onToggleCollapse }: NavbarProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinkClass = (active: boolean) =>
    `group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150 ${
      collapsed ? "lg:justify-center lg:px-2" : ""
    } ${
      active
        ? "border border-[#2E2E2E] bg-[#191919] text-[#F5F5F5] shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]"
        : "border border-transparent text-[#A3A3A3] hover:bg-[#141414] hover:text-[#F5F5F5]"
    }`;

  if (!user) {
    return (
      <header className="sticky top-0 z-30 border-b border-[#292929] bg-[#080808]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/login" className="shrink-0">
            <BrandLogo variant="dark" />
          </Link>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="rounded-xl border border-[#292929] bg-[#111111] px-3.5 py-2 text-sm font-medium text-[#F5F5F5] transition hover:border-[#333333] hover:bg-[#191919]"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="rounded-xl bg-[#F5F5F5] px-4 py-2 text-sm font-semibold text-[#080808] transition hover:bg-white"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>
    );
  }

  const closeMobile = () => setMobileOpen(false);

  const renderLabel = (label: string) => (
    <span className={collapsed ? "lg:sr-only" : "truncate"}>{label}</span>
  );

  const renderGroupHeading = (title: string) => (
    <p
      className={`px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#737373] ${
        collapsed ? "lg:sr-only" : ""
      }`}
    >
      {title}
    </p>
  );

  const renderLinks = () => (
    <nav aria-label="Primary navigation" className="flex flex-1 flex-col gap-5 overflow-y-auto pr-0.5">
      <div>
        {renderGroupHeading("Workspace")}
        <div className="space-y-1">
          <Link
            to="/inventions"
            title="Inventions"
            onClick={closeMobile}
            className={navLinkClass(
              location.pathname === "/" ||
                (location.pathname.startsWith("/inventions") &&
                  location.pathname !== "/inventions/new")
            )}
          >
            <FolderKanban className="h-4 w-4 shrink-0" />
            {renderLabel("Inventions")}
          </Link>

          <Link
            to="/inventions/new"
            title="New Invention"
            onClick={closeMobile}
            className={navLinkClass(location.pathname === "/inventions/new")}
          >
            <FilePlus2 className="h-4 w-4 shrink-0" />
            {renderLabel("New Invention")}
          </Link>

          <Link
            to="/analyses"
            title="Analyses"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/analyses"))}
          >
            <Activity className="h-4 w-4 shrink-0" />
            {renderLabel("Analyses")}
          </Link>
        </div>
      </div>

      <div className="border-t border-[#1C1C1C] pt-4">
        {renderGroupHeading("Research")}
        <div className="space-y-1">
          <Link
            to="/search"
            title="Patent Search"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/search"))}
          >
            <Search className="h-4 w-4 shrink-0" />
            {renderLabel("Patent Search")}
          </Link>

          <Link
            to="/reports"
            title="My Reports"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/reports"))}
          >
            <FileText className="h-4 w-4 shrink-0" />
            {renderLabel("My Reports")}
          </Link>
        </div>
      </div>

      <div className="border-t border-[#1C1C1C] pt-4">
        {renderGroupHeading("Knowledge & Help")}
        <div className="space-y-1">
          <Link
            to="/learn"
            title="Learn IPR"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/learn"))}
          >
            <BookOpen className="h-4 w-4 shrink-0" />
            {renderLabel("Learn IPR")}
          </Link>

          <Link
            to="/support"
            title="Support"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/support"))}
          >
            <LifeBuoy className="h-4 w-4 shrink-0" />
            {renderLabel("Support")}
          </Link>
        </div>
      </div>

      {user.role === "admin" && (
        <div className="border-t border-[#1C1C1C] pt-4">
          {renderGroupHeading("Governance")}
          <div className="space-y-1">
            <Link
              to="/admin"
              title="Admin"
              onClick={closeMobile}
              className={navLinkClass(location.pathname.startsWith("/admin"))}
            >
              <ShieldCheck className="h-4 w-4 shrink-0 text-[#C9A66B]" />
              {renderLabel("Admin")}
            </Link>
          </div>
        </div>
      )}
    </nav>
  );

  return (
    <>
      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#292929] bg-[#0C0C0C]/95 px-4 py-3 text-[#F5F5F5] backdrop-blur-md lg:hidden">
        <Link to="/inventions" className="shrink-0">
          <BrandLogo variant="dark" compact />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#292929] bg-[#171717] text-[#F5F5F5] transition hover:bg-[#202020]"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile drawer overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={closeMobile}
            aria-hidden="true"
          />
          <aside className="relative z-50 flex h-full w-72 flex-col border-r border-[#292929] bg-[#0C0C0C] px-4 py-5 text-[#F5F5F5] shadow-2xl">
            <div className="mb-6 flex items-center justify-between">
              <Link to="/inventions" onClick={closeMobile}>
                <BrandLogo variant="dark" />
              </Link>
              <button
                type="button"
                onClick={closeMobile}
                aria-label="Close drawer"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#292929] bg-[#171717] text-[#A3A3A3] hover:text-[#F5F5F5]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderLinks()}
            <div className="mt-4 border-t border-[#1F1F1F] pt-4">
              <Link
                to="/profile"
                onClick={closeMobile}
                className={navLinkClass(location.pathname.startsWith("/profile"))}
              >
                <UserCircle className="h-4 w-4 shrink-0" />
                <span className="truncate">Profile</span>
              </Link>
              <div className="mt-2 rounded-xl border border-[#242424] bg-[#111111] px-3 py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-[#F5F5F5]">
                      {user.name}
                    </p>
                    <p className="truncate text-[11px] uppercase tracking-wider text-[#737373]">
                      {user.role}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    closeMobile();
                    void logout();
                  }}
                  className="mt-2.5 flex w-full items-center justify-center gap-2 rounded-lg border border-[#292929] bg-[#171717] px-3 py-2 text-xs font-semibold text-[#F5F5F5] transition hover:bg-[#202020]"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Logout
                </button>
              </div>
            </div>
          </aside>
        </div>
      )}

      {/* Desktop Left Vertical Monochrome Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-[#292929] bg-[#0C0C0C] py-5 text-[#F5F5F5] transition-[width,padding] duration-200 lg:flex ${
          collapsed ? "w-[76px] px-2.5" : "w-64 px-4"
        }`}
      >
        <div
          className={`mb-6 flex items-center ${
            collapsed ? "flex-col gap-3" : "justify-between px-1"
          }`}
        >
          <Link to="/inventions" className="block" title="IPR Guide Workspace">
            <BrandLogo variant="dark" compact={collapsed} />
          </Link>
          {onToggleCollapse && (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#242424] bg-[#141414] text-[#A3A3A3] transition hover:border-[#333333] hover:text-[#F5F5F5]"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <PanelLeftClose className="h-4 w-4" />
              )}
            </button>
          )}
        </div>

        {renderLinks()}

        <div className="mt-4 space-y-2 border-t border-[#1C1C1C] pt-4">
          <Link
            to="/profile"
            title="Profile"
            className={navLinkClass(location.pathname.startsWith("/profile"))}
          >
            <UserCircle className="h-4 w-4 shrink-0" />
            {renderLabel("Profile")}
          </Link>

          <div
            className={`rounded-xl border border-[#242424] bg-[#111111] ${
              collapsed ? "p-2 text-center" : "p-3"
            }`}
          >
            {!collapsed && (
              <div className="mb-2.5 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-[#F5F5F5]">
                    {user.name}
                  </p>
                  <p className="truncate text-[10px] font-medium uppercase tracking-[0.12em] text-[#737373]">
                    {user.role}
                  </p>
                </div>
                <span className="inline-flex shrink-0 items-center rounded-md border border-[#292929] bg-[#191919] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#A3A3A3]">
                  {user.role}
                </span>
              </div>
            )}
            <button
              type="button"
              onClick={() => void logout()}
              title="Logout"
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-[#292929] bg-[#171717] px-3 py-2 text-xs font-semibold text-[#F5F5F5] transition hover:border-[#333333] hover:bg-[#202020]"
            >
              <LogOut className="h-3.5 w-3.5 shrink-0" />
              <span className={collapsed ? "sr-only" : ""}>Logout</span>
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
