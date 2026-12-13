import { Search } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getUserDisplayName, getUserInitials } from "../utils/userDisplay";

interface CrumbPair {
  section: string;
  page: string;
}

function resolveBreadcrumb(pathname: string): CrumbPair {
  if (pathname === "/" || pathname === "/overview") {
    return { section: "Workspace", page: "Overview" };
  }
  if (pathname === "/inventions/new") {
    return { section: "Workspace", page: "New invention" };
  }
  if (pathname.endsWith("/edit") && pathname.startsWith("/inventions/")) {
    return { section: "Workspace", page: "Edit invention" };
  }
  if (pathname.startsWith("/inventions/")) {
    return { section: "Workspace", page: "Invention details" };
  }
  if (pathname.startsWith("/inventions")) {
    return { section: "Workspace", page: "My inventions" };
  }
  if (pathname.startsWith("/analyses")) {
    return { section: "Workspace", page: "AI analyses" };
  }
  if (pathname.startsWith("/search")) {
    return { section: "Research", page: "Prior-art search" };
  }
  if (pathname.startsWith("/reports")) {
    return { section: "Workspace", page: "Reports" };
  }
  if (pathname.startsWith("/learn/")) {
    return { section: "Resources", page: "Guide overview" };
  }
  if (pathname.startsWith("/learn")) {
    return { section: "Resources", page: "Learn IPR" };
  }
  if (pathname.startsWith("/support")) {
    return { section: "Resources", page: "Help & support" };
  }
  if (pathname.startsWith("/profile")) {
    return { section: "Account", page: "Profile & settings" };
  }
  if (pathname.startsWith("/admin/data-sources")) {
    return { section: "Governance", page: "Data sources" };
  }
  if (pathname.startsWith("/admin/system-logs")) {
    return { section: "Governance", page: "System logs" };
  }
  if (pathname.startsWith("/admin")) {
    return { section: "Governance", page: "Admin console" };
  }
  return { section: "Workspace", page: "Overview" };
}

export function TopHeader() {
  const { user, isLoading } = useAuth();
  const location = useLocation();
  const crumb = resolveBreadcrumb(location.pathname);

  if (!user) return null;

  const initials = getUserInitials(user);
  const fullName = getUserDisplayName(user);

  return (
    <header className="sticky top-0 z-20 hidden h-14 items-center justify-between border-b border-[#202020] bg-[#0A0A0A]/95 px-6 backdrop-blur-md lg:flex lg:px-10">
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs">
        <span className="text-[#858585]">{crumb.section}</span>
        <span className="text-[#404040]" aria-hidden="true">
          &gt;
        </span>
        <span className="font-medium text-[#E5E5E5]">{crumb.page}</span>
      </nav>

      <div className="flex items-center gap-3">
        <Link
          to="/search"
          aria-label="Open prior-art search"
          className="group inline-flex h-8 items-center gap-2 rounded-lg border border-[#242424] bg-[#121212] px-3 text-xs text-[#858585] transition-all duration-150 hover:border-[#404040] hover:bg-[#171717] hover:text-[#F5F5F5] active:scale-[0.98]"
        >
          <Search className="h-3.5 w-3.5 transition-transform duration-150 group-hover:scale-110" />
          <span>Search prior art</span>
        </Link>

        {isLoading ? (
          <div className="h-7 w-7 animate-pulse rounded-full bg-[#202020]" />
        ) : (
          <Link
            to="/profile"
            title={fullName || "Account profile"}
            aria-label={`Account profile for ${fullName || "user"}`}
            className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-[#2E2E2E] bg-[#171717] text-[11px] font-semibold tracking-tight text-[#F5F5F5] transition-all duration-150 hover:scale-105 hover:border-[#BBA47A]/60 hover:bg-[#202020] active:scale-95"
          >
            {initials}
          </Link>
        )}
      </div>
    </header>
  );
}
