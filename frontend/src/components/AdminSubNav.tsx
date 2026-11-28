import { Link, useLocation, useSearchParams } from "react-router-dom";
import {
  ClipboardCheck,
  Database,
  LayoutDashboard,
  LifeBuoy,
  ScrollText,
  Users,
} from "lucide-react";

export function AdminSubNav() {
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const currentTab = searchParams.get("tab") || "overview";

  const isDashboardRoot = location.pathname === "/admin";

  const linkClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition ${
      active
        ? "bg-gradient-to-r from-[#7775E8] to-[#478BFA] text-white shadow-sm"
        : "text-slate-600 hover:bg-white/80 hover:text-[#27264D]"
    }`;

  return (
    <nav
      aria-label="Admin section navigation"
      className="ipr-glass flex flex-wrap items-center gap-1.5 rounded-2xl p-1.5"
    >
      <Link
        to="/admin"
        className={linkClass(isDashboardRoot && currentTab === "overview")}
      >
        <LayoutDashboard className="h-4 w-4" />
        Admin Dashboard
      </Link>
      <Link
        to="/admin?tab=users"
        className={linkClass(isDashboardRoot && currentTab === "users")}
      >
        <Users className="h-4 w-4" />
        User Management
      </Link>
      <Link
        to="/admin?tab=tickets"
        className={linkClass(isDashboardRoot && currentTab === "tickets")}
      >
        <LifeBuoy className="h-4 w-4" />
        Support Queue
      </Link>
      <Link
        to="/admin?tab=activity"
        className={linkClass(isDashboardRoot && currentTab === "activity")}
      >
        <ClipboardCheck className="h-4 w-4" />
        Activity Log
      </Link>
      <Link
        to="/admin/data-sources"
        className={linkClass(location.pathname.startsWith("/admin/data-sources"))}
      >
        <Database className="h-4 w-4" />
        Data Sources
      </Link>
      <Link
        to="/admin/system-logs"
        className={linkClass(location.pathname.startsWith("/admin/system-logs"))}
      >
        <ScrollText className="h-4 w-4" />
        System Logs
      </Link>
    </nav>
  );
}
