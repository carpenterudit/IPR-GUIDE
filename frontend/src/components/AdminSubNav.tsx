import {
  ClipboardCheck,
  Database,
  LayoutDashboard,
  LifeBuoy,
  ScrollText,
  Users,
} from "lucide-react";
import { Link, useLocation } from "react-router-dom";

export function AdminSubNav() {
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  const currentTab = params.get("tab") ?? "overview";
  const isDashboardRoot = location.pathname === "/admin";

  const linkClass = (active: boolean) =>
    `inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition-all whitespace-nowrap ${
      active
        ? "border-[#F5F5F5]/20 bg-[#F5F5F5] text-[#080808] shadow-sm"
        : "border-transparent text-[#A3A3A3] hover:border-[#292929] hover:bg-[#191919] hover:text-[#F5F5F5]"
    }`;

  return (
    <nav
      aria-label="Admin sections"
      className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[#292929] bg-[#111111] p-1.5"
    >
      <Link
        to="/admin"
        className={linkClass(isDashboardRoot && currentTab === "overview")}
      >
        <LayoutDashboard className="h-3.5 w-3.5" />
        Admin Dashboard
      </Link>
      <Link
        to="/admin?tab=users"
        className={linkClass(isDashboardRoot && currentTab === "users")}
      >
        <Users className="h-3.5 w-3.5" />
        User Management
      </Link>
      <Link
        to="/admin?tab=tickets"
        className={linkClass(isDashboardRoot && currentTab === "tickets")}
      >
        <LifeBuoy className="h-3.5 w-3.5" />
        Support Queue
      </Link>
      <Link
        to="/admin?tab=activity"
        className={linkClass(isDashboardRoot && currentTab === "activity")}
      >
        <ClipboardCheck className="h-3.5 w-3.5" />
        Activity Log
      </Link>
      <Link
        to="/admin/data-sources"
        className={linkClass(location.pathname.startsWith("/admin/data-sources"))}
      >
        <Database className="h-3.5 w-3.5" />
        Data Sources
      </Link>
      <Link
        to="/admin/system-logs"
        className={linkClass(location.pathname.startsWith("/admin/system-logs"))}
      >
        <ScrollText className="h-3.5 w-3.5" />
        System Logs
      </Link>
    </nav>
  );
}
