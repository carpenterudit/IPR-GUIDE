import { useState } from "react";
import {
  Activity,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  FilePlus2,
  FileText,
  LayoutGrid,
  LifeBuoy,
  Lightbulb,
  LogOut,
  Menu,
  PanelLeftOpen,
  Search,
  ShieldCheck,
  UserCircle,
  X,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getUserDisplayName, getUserInitials } from "../utils/userDisplay";
import { BrandLogo } from "./BrandLogo";

interface NavbarProps {
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}

export function Navbar({ collapsed = false, onToggleCollapse }: NavbarProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (!user) {
    return (
      <header className="sticky top-0 z-30 border-b border-[#202020] bg-[#0A0A0A]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/login" className="shrink-0">
            <BrandLogo variant="dark" />
          </Link>
          <div className="flex items-center gap-3">
            <Link
              to="/login"
              className="rounded-lg border border-[#292929] bg-[#121212] px-3.5 py-1.5 text-xs font-medium text-[#F5F5F5] transition hover:border-[#404040] hover:bg-[#1D1D1D]"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="rounded-lg bg-[#F5F5F5] px-4 py-1.5 text-xs font-semibold text-[#111111] transition hover:bg-white"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>
    );
  }

  const closeMobile = () => setMobileOpen(false);
  const displayName = getUserDisplayName(user);
  const initials = getUserInitials(user);
  const workspaceSubtitle = user.organization?.trim() || "Personal workspace";

  const navLinkClass = (active: boolean) =>
    `group relative flex items-center gap-2.5 rounded-[8px] px-3 py-2 text-[13px] font-medium transition-all duration-150 ${
      collapsed ? "lg:justify-center lg:px-2" : ""
    } ${
      active
        ? "border border-[#2E2E2E] bg-[#202020] text-[#F5F5F5] shadow-[inset_0_1px_0_rgba(255,255,255,0.03)]"
        : "border border-transparent text-[#858585] hover:translate-x-0.5 hover:bg-[#161616] hover:text-[#F5F5F5]"
    }`;

  const renderActiveBar = (active: boolean) =>
    active ? (
      <span
        aria-hidden="true"
        className="absolute bottom-1.5 left-0 top-1.5 w-[2.5px] rounded-full bg-[#BBA47A]"
      />
    ) : null;

  const renderLabel = (label: string) => (
    <span className={collapsed ? "lg:sr-only" : "truncate"}>{label}</span>
  );

  const renderGroupHeading = (title: string) => (
    <p
      className={`px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.15em] text-[#737373] ${
        collapsed ? "lg:sr-only" : ""
      }`}
    >
      {title}
    </p>
  );

  const isOverviewActive =
    location.pathname === "/" || location.pathname === "/overview";
  const isInventionsActive =
    location.pathname.startsWith("/inventions") &&
    location.pathname !== "/inventions/new";

  const renderLinks = () => (
    <nav aria-label="Primary navigation" className="flex flex-1 flex-col gap-5 overflow-y-auto pr-0.5">
      <div>
        {renderGroupHeading("Workspace")}
        <div className="space-y-0.5">
          <Link
            to="/"
            title="Overview"
            onClick={closeMobile}
            className={navLinkClass(isOverviewActive)}
          >
            {renderActiveBar(isOverviewActive)}
            <LayoutGrid className={`h-4 w-4 shrink-0 ${isOverviewActive ? "text-[#F5F5F5]" : ""}`} />
            {renderLabel("Overview")}
          </Link>

          <Link
            to="/inventions"
            title="My inventions"
            onClick={closeMobile}
            className={navLinkClass(isInventionsActive)}
          >
            {renderActiveBar(isInventionsActive)}
            <Lightbulb className={`h-4 w-4 shrink-0 ${isInventionsActive ? "text-[#F5F5F5]" : ""}`} />
            {renderLabel("My inventions")}
          </Link>

          <Link
            to="/inventions/new"
            title="New invention"
            onClick={closeMobile}
            className={navLinkClass(location.pathname === "/inventions/new")}
          >
            {renderActiveBar(location.pathname === "/inventions/new")}
            <FilePlus2
              className={`h-4 w-4 shrink-0 ${
                location.pathname === "/inventions/new" ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("New invention")}
          </Link>

          <Link
            to="/analyses"
            title="AI analyses"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/analyses"))}
          >
            {renderActiveBar(location.pathname.startsWith("/analyses"))}
            <Activity
              className={`h-4 w-4 shrink-0 ${
                location.pathname.startsWith("/analyses") ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("AI analyses")}
          </Link>

          <Link
            to="/search"
            title="Prior-art search"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/search"))}
          >
            {renderActiveBar(location.pathname.startsWith("/search"))}
            <Search
              className={`h-4 w-4 shrink-0 ${
                location.pathname.startsWith("/search") ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("Prior-art search")}
          </Link>

          <Link
            to="/reports"
            title="Reports"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/reports"))}
          >
            {renderActiveBar(location.pathname.startsWith("/reports"))}
            <FileText
              className={`h-4 w-4 shrink-0 ${
                location.pathname.startsWith("/reports") ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("Reports")}
          </Link>
        </div>
      </div>

      <div>
        {renderGroupHeading("Resources")}
        <div className="space-y-0.5">
          <Link
            to="/learn"
            title="Learn IPR"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/learn"))}
          >
            {renderActiveBar(location.pathname.startsWith("/learn"))}
            <BookOpen
              className={`h-4 w-4 shrink-0 ${
                location.pathname.startsWith("/learn") ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("Learn IPR")}
          </Link>

          <Link
            to="/support"
            title="Help & support"
            onClick={closeMobile}
            className={navLinkClass(location.pathname.startsWith("/support"))}
          >
            {renderActiveBar(location.pathname.startsWith("/support"))}
            <LifeBuoy
              className={`h-4 w-4 shrink-0 ${
                location.pathname.startsWith("/support") ? "text-[#F5F5F5]" : ""
              }`}
            />
            {renderLabel("Help & support")}
          </Link>
        </div>
      </div>

      {user.role === "admin" && (
        <div>
          {renderGroupHeading("Governance")}
          <div className="space-y-0.5">
            <Link
              to="/admin"
              title="Admin"
              onClick={closeMobile}
              className={navLinkClass(location.pathname.startsWith("/admin"))}
            >
              {renderActiveBar(location.pathname.startsWith("/admin"))}
              <ShieldCheck className="h-4 w-4 shrink-0 text-[#BBA47A]" />
              {renderLabel("Admin")}
            </Link>
          </div>
        </div>
      )}
    </nav>
  );

  const renderWorkspaceCard = (isMobileDrawer = false) => {
    if (collapsed && !isMobileDrawer) {
      return (
        <Link
          to="/profile"
          title={`${displayName} — ${workspaceSubtitle}`}
          className="mb-4 flex h-10 w-full items-center justify-center rounded-lg border border-[#222222] bg-[#121212] text-xs font-semibold text-[#F5F5F5] transition hover:border-[#333333]"
        >
          {initials}
        </Link>
      );
    }

    return (
      <Link
        to="/profile"
        onClick={isMobileDrawer ? closeMobile : undefined}
        className="mb-5 flex items-center gap-2.5 rounded-[10px] border border-[#222222] bg-[#121212] p-2.5 transition hover:border-[#333333] hover:bg-[#171717]"
      >
        <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#2D2D2D] bg-[#191919] text-xs font-semibold text-[#F5F5F5]">
          {initials}
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-xs font-semibold text-[#F5F5F5]">{displayName}</p>
          <p className="truncate text-[11px] text-[#858585]">{workspaceSubtitle}</p>
        </div>
      </Link>
    );
  };

  const renderResponsibleCard = (isMobileDrawer = false) => {
    if (collapsed && !isMobileDrawer) return null;
    return (
      <Link
        to="/learn"
        onClick={isMobileDrawer ? closeMobile : undefined}
        className="group flex items-center justify-between gap-2 rounded-[10px] border border-[#202020] bg-[#121212] px-3 py-2.5 transition-all duration-150 hover:border-[#3A3A3A] hover:bg-[#171717]"
      >
        <div className="flex min-w-0 items-start gap-2">
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#BBA47A] transition-transform duration-200 group-hover:scale-110" />
          <div className="min-w-0">
            <p className="truncate text-[11.5px] font-medium text-[#E5E5E5]">
              Research responsibly
            </p>
            <p className="truncate text-[10.5px] text-[#737373]">
              Learn about using IPR Guide
            </p>
          </div>
        </div>
        <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[#737373] transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-[#F5F5F5]" />
      </Link>
    );
  };

  const renderAccountFooter = (isMobileDrawer = false) => (
    <div className="mt-3 space-y-2 border-t border-[#202020] pt-3">
      {renderResponsibleCard(isMobileDrawer)}

      <Link
        to="/profile"
        title="Profile"
        onClick={isMobileDrawer ? closeMobile : undefined}
        className={navLinkClass(location.pathname.startsWith("/profile"))}
      >
        {renderActiveBar(location.pathname.startsWith("/profile"))}
        <UserCircle className="h-4 w-4 shrink-0" />
        {renderLabel("Profile")}
      </Link>

      <div
        className={`flex items-center justify-between gap-2 rounded-[10px] px-2 py-1.5 ${
          collapsed && !isMobileDrawer ? "flex-col" : ""
        }`}
      >
        {(!collapsed || isMobileDrawer) && (
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[#2D2D2D] bg-[#191919] text-[10px] font-semibold text-[#F5F5F5]">
              {initials}
            </span>
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-[#F5F5F5]">{displayName}</p>
              <p className="truncate text-[10px] capitalize text-[#737373]">
                {user.role === "admin" ? "Administrator" : "Personal account"}
              </p>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={() => {
            if (isMobileDrawer) closeMobile();
            void logout();
          }}
          title="Logout"
          aria-label="Logout"
          className="inline-flex h-8 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-[#242424] bg-[#141414] px-2.5 text-xs font-medium text-[#A3A3A3] transition-all duration-150 hover:border-[#3A3A3A] hover:bg-[#1D1D1D] hover:text-[#F5F5F5] active:scale-[0.97]"
        >
          <LogOut className="h-3.5 w-3.5 shrink-0" />
          <span className={collapsed && !isMobileDrawer ? "sr-only" : ""}>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#202020] bg-[#0D0D0D]/95 px-4 py-3 text-[#F5F5F5] backdrop-blur-md lg:hidden">
        <Link to="/" className="shrink-0">
          <BrandLogo variant="dark" compact />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[#292929] bg-[#171717] text-[#F5F5F5] transition hover:bg-[#202020]"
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
            className="ipr-modal-backdrop fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={closeMobile}
            aria-hidden="true"
          />
          <aside className="ipr-drawer-panel relative z-50 flex h-full w-64 flex-col border-r border-[#202020] bg-[#0D0D0D] px-3.5 py-4 text-[#F5F5F5] shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-[#202020] pb-3.5">
              <Link to="/" onClick={closeMobile}>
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
            {renderWorkspaceCard(true)}
            {renderLinks()}
            {renderAccountFooter(true)}
          </aside>
        </div>
      )}

      {/* Desktop Left Vertical Editorial Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-[#202020] bg-[#0D0D0D] py-4 text-[#F5F5F5] transition-[width,padding] duration-200 lg:flex ${
          collapsed ? "w-[72px] px-2.5" : "w-[240px] px-3.5"
        }`}
      >
        <div
          className={`mb-4 flex items-center border-b border-[#202020] pb-3.5 ${
            collapsed ? "flex-col gap-3" : "justify-between px-1"
          }`}
        >
          <Link to="/" className="block" title="IPR Guide Overview">
            <BrandLogo variant="dark" compact={collapsed} />
          </Link>
          {onToggleCollapse && (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-[#858585] transition hover:bg-[#171717] hover:text-[#F5F5F5]"
            >
              {collapsed ? (
                <PanelLeftOpen className="h-4 w-4" />
              ) : (
                <ChevronLeft className="h-4 w-4" />
              )}
            </button>
          )}
        </div>

        {renderWorkspaceCard(false)}
        {renderLinks()}
        {renderAccountFooter(false)}
      </aside>
    </>
  );
}
