import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  Clock,
  FileText,
  Lightbulb,
  Plus,
} from "lucide-react";
import { Link } from "react-router-dom";
import { listAnalysisHistory } from "../api/analysisApi";
import { listInventions } from "../api/inventionApi";
import { listMyReports } from "../api/reportApi";
import { ResearchHero } from "../components/ResearchHero";
import { useAuth } from "../context/AuthContext";
import type { InventionStatus } from "../types/api";
import { formatEditorialDate, getUserGreeting } from "../utils/userDisplay";

interface ActivityEntry {
  id: string;
  label: string;
  subject: string;
  dateIso: string;
  to: string;
}

function formatShortStatus(status: InventionStatus): { label: string; dot: string } {
  if (status === "submitted") {
    return { label: "Submitted", dot: "bg-emerald-400" };
  }
  if (status === "archived") {
    return { label: "Archived", dot: "bg-[#737373]" };
  }
  return { label: "Draft", dot: "bg-[#BBA47A]" };
}

export function OverviewPage() {
  const { user, isLoading: authLoading } = useAuth();

  const inventionsQuery = useQuery({
    queryKey: ["overview-inventions"],
    queryFn: () => listInventions({ limit: 50 }),
    enabled: Boolean(user),
  });

  const analysesQuery = useQuery({
    queryKey: ["overview-analyses"],
    queryFn: () => listAnalysisHistory({ limit: 5 }),
    enabled: Boolean(user),
  });

  const reportsQuery = useQuery({
    queryKey: ["overview-reports"],
    queryFn: () => listMyReports({ limit: 5 }),
    enabled: Boolean(user),
  });

  const inventions = inventionsQuery.data?.items ?? [];
  const totalInventions = inventionsQuery.data?.total;
  const totalDocuments = inventionsQuery.data
    ? inventions.reduce((acc, inv) => acc + (inv.document_count ?? 0), 0)
    : null;
  const totalReports = reportsQuery.data?.total;

  const topInventions = inventions.slice(0, 3);

  const recentActivity: ActivityEntry[] = [
    ...(analysesQuery.data?.items ?? []).slice(0, 3).map((run) => ({
      id: `run-${run.analysis_id}`,
      label: `Analysis pipeline (${run.status.replace(/_/g, " ")})`,
      subject: run.invention_title,
      dateIso: run.updated_at || run.created_at,
      to: `/inventions/${run.invention_id}`,
    })),
    ...(reportsQuery.data?.items ?? []).slice(0, 2).map((rep) => ({
      id: `rep-${rep.report_id}`,
      label: "Research report prepared",
      subject: rep.report_title,
      dateIso: rep.generated_at,
      to: "/reports",
    })),
    ...inventions.slice(0, 3).map((inv) => ({
      id: `inv-${inv.invention_id}`,
      label: inv.status === "submitted" ? "Disclosure submitted" : "Invention draft updated",
      subject: inv.title,
      dateIso: inv.updated_at,
      to: `/inventions/${inv.invention_id}`,
    })),
  ]
    .sort((a, b) => new Date(b.dateIso).getTime() - new Date(a.dateIso).getTime())
    .slice(0, 4);

  const formatMetric = (value: number | undefined | null, loading: boolean) => {
    if (loading) return "--";
    if (value === null || value === undefined) return "00";
    return String(value).padStart(2, "0");
  };

  const todayLabel = formatEditorialDate();
  const workspaceTag = user?.organization?.trim()
    ? `${user.organization.trim().toUpperCase()} WORKSPACE`
    : "PERSONAL WORKSPACE";

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6 lg:px-10">
      {/* Greeting & Primary CTA */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            {todayLabel} &mdash; {workspaceTag}
          </p>
          {authLoading ? (
            <div className="mt-2 h-10 w-56 animate-pulse rounded-lg bg-[#171717]" />
          ) : (
            <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[36px] sm:leading-tight">
              {getUserGreeting(user)}
            </h1>
          )}
          <p className="mt-1.5 text-sm text-[#A3A3A3]">
            A clearer place to move your ideas forward.
          </p>
        </div>

        <Link
          to="/inventions/new"
          className="inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-white hover:shadow-md active:translate-y-0 active:scale-[0.98]"
        >
          <Plus className="h-3.5 w-3.5" />
          New invention
        </Link>
      </div>

      {/* Hero (64%) + Live Workspace Statistics (36%) */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <ResearchHero
            eyebrow="YOUR RESEARCH, IN FOCUS"
            title="Keep the signal."
            italicTitle="Find the next question."
            description="Pick up where you left off, or begin with a new idea."
            actionLabel="View all inventions"
            actionTo="/inventions"
            actionStyle="link"
            imageSrc="/images/ipr/overview-research-desk.webp"
            imageAlt="Dark wooden research desk with a modern matte black laptop, open ivory notebook, fountain pen, and warm filament lamp"
          />
        </div>

        <aside
          aria-label="Workspace statistics"
          className="flex flex-col justify-between rounded-[14px] border border-[#242424] bg-[#121212] px-6 py-2 lg:col-span-4"
        >
          <div className="divide-y divide-[#202020]">
            <div className="-mx-2 flex items-center justify-between gap-4 rounded-lg px-2 py-5 transition-colors duration-150 hover:bg-[#171717]/60">
              <div>
                <p className="text-sm font-medium text-[#E5E5E5]">Active inventions</p>
                <p className="mt-0.5 text-xs text-[#737373]">Across your workspace</p>
              </div>
              <span className="text-2xl font-normal tracking-tight text-[#F5F5F5] transition-colors">
                {formatMetric(totalInventions, inventionsQuery.isLoading)}
              </span>
            </div>

            <div className="-mx-2 flex items-center justify-between gap-4 rounded-lg px-2 py-5 transition-colors duration-150 hover:bg-[#171717]/60">
              <div>
                <p className="text-sm font-medium text-[#E5E5E5]">Research documents</p>
                <p className="mt-0.5 text-xs text-[#737373]">Attached to disclosures</p>
              </div>
              <span className="text-2xl font-normal tracking-tight text-[#F5F5F5] transition-colors">
                {formatMetric(totalDocuments, inventionsQuery.isLoading)}
              </span>
            </div>

            <div className="-mx-2 flex items-center justify-between gap-4 rounded-lg px-2 py-5 transition-colors duration-150 hover:bg-[#171717]/60">
              <div>
                <p className="text-sm font-medium text-[#E5E5E5]">Reports</p>
                <p className="mt-0.5 text-xs text-[#737373]">Ready to revisit</p>
              </div>
              <span className="text-2xl font-normal tracking-tight text-[#F5F5F5] transition-colors">
                {formatMetric(totalReports, reportsQuery.isLoading)}
              </span>
            </div>
          </div>
        </aside>
      </div>

      {/* Your Inventions Preview Grid */}
      <section className="space-y-4">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">
              In progress
            </p>
            <h2 className="mt-1 text-lg font-semibold tracking-tight text-[#F5F5F5]">
              Your inventions
            </h2>
          </div>
          <Link
            to="/inventions"
            className="inline-flex items-center gap-1 text-xs font-medium text-[#A3A3A3] transition hover:text-[#F5F5F5]"
          >
            All inventions
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {inventionsQuery.isLoading ? (
          <div className="grid gap-4 md:grid-cols-3">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="h-44 animate-pulse rounded-xl border border-[#202020] bg-[#121212]"
              />
            ))}
          </div>
        ) : topInventions.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#292929] bg-[#121212] p-8 text-center">
            <Lightbulb className="mx-auto h-7 w-7 text-[#737373]" />
            <p className="mt-2.5 text-sm font-medium text-[#F5F5F5]">No inventions yet</p>
            <p className="mx-auto mt-1 max-w-md text-xs text-[#858585]">
              Create your first technical disclosure to upload specifications, discover prior art,
              and generate structured research reports.
            </p>
            <Link
              to="/inventions/new"
              className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] transition hover:bg-white"
            >
              <Plus className="h-3.5 w-3.5" />
              New invention
            </Link>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-3">
            {topInventions.map((inv) => {
              const badge = formatShortStatus(inv.status);
              return (
                <Link
                  key={inv.invention_id}
                  to={`/inventions/${inv.invention_id}`}
                  className="ipr-card-interactive group flex flex-col justify-between rounded-xl border border-[#242424] bg-[#121212] p-5"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 text-xs text-[#A3A3A3]">
                      <span className="inline-flex items-center gap-1.5">
                        <span className={`h-1.5 w-1.5 rounded-full ${badge.dot}`} />
                        {badge.label}
                      </span>
                      <ArrowUpRight className="h-3.5 w-3.5 text-[#737373] transition-all duration-150 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-[#F5F5F5]" />
                    </div>
                    <h3 className="mt-3 line-clamp-2 text-[15px] font-semibold leading-snug text-[#F5F5F5]">
                      {inv.title}
                    </h3>
                    <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[#858585]">
                      {inv.technical_field
                        ? `Technical domain: ${inv.technical_field}`
                        : "Structured invention disclosure prepared for preliminary IP research."}
                    </p>

                    <div className="mt-4 flex flex-wrap gap-1.5">
                      <span className="rounded border border-[#242424] bg-[#0D0D0D] px-2 py-0.5 font-mono text-[10.5px] text-[#858585]">
                        {inv.invention_id.slice(0, 8).toUpperCase()}
                      </span>
                      {inv.technical_field && (
                        <span className="max-w-[160px] truncate rounded border border-[#242424] bg-[#0D0D0D] px-2 py-0.5 text-[10.5px] text-[#A3A3A3]">
                          {inv.technical_field}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="mt-5 flex items-center justify-between border-t border-[#202020] pt-3 text-[11px] text-[#737373]">
                    <span className="inline-flex items-center gap-1">
                      <FileText className="h-3 w-3" />
                      {inv.document_count} document{inv.document_count === 1 ? "" : "s"}
                    </span>
                    <span>Updated {new Date(inv.updated_at).toLocaleDateString()}</span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Recent Activity + Static Guidance */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <section className="rounded-[14px] border border-[#242424] bg-[#121212] p-6 lg:col-span-7">
          <div className="flex items-center justify-between border-b border-[#202020] pb-4">
            <div>
              <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">
                Research journey
              </p>
              <h2 className="mt-0.5 text-base font-semibold text-[#F5F5F5]">Recent activity</h2>
            </div>
            <Link
              to="/analyses"
              className="text-xs font-medium text-[#858585] transition hover:text-[#F5F5F5]"
            >
              View analyses
            </Link>
          </div>

          {recentActivity.length === 0 ? (
            <div className="py-8 text-center text-xs text-[#737373]">
              No recent workspace activity recorded yet. Create a disclosure or run an analysis to
              track updates here.
            </div>
          ) : (
            <div className="divide-y divide-[#202020]">
              {recentActivity.map((entry) => (
                <Link
                  key={entry.id}
                  to={entry.to}
                  className="ipr-row-interactive -mx-2 flex items-center justify-between gap-4 rounded-lg px-2 py-3.5"
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-[#737373]" />
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium text-[#E5E5E5]">{entry.label}</p>
                      <p className="truncate text-xs text-[#858585]">{entry.subject}</p>
                    </div>
                  </div>
                  <span className="shrink-0 text-[11px] text-[#737373]">
                    {new Date(entry.dateIso).toLocaleDateString()}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>

        <aside className="ipr-card-interactive flex flex-col justify-between rounded-[14px] border border-[#242424] bg-[#121212] p-6 lg:col-span-5">
          <div>
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#292929] bg-[#171717]">
              <Lightbulb className="h-4 w-4 text-[#BBA47A]" />
            </span>
            <p className="mt-4 text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">
              Research guidance
            </p>
            <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-[#F5F5F5]">
              Make a little room for the unknown.
            </h2>
            <p className="mt-2 text-xs leading-relaxed text-[#A3A3A3]">
              Capture what you know about an invention’s structural mechanisms and technical
              problem before running prior-art screening or similarity reviews.
            </p>
          </div>

          <div className="mt-6 border-t border-[#202020] pt-4">
            <Link
              to="/inventions/new"
              className="group inline-flex items-center gap-2 text-xs font-medium text-[#F5F5F5] transition hover:text-[#D2C5AE]"
            >
              Start a new disclosure
              <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
            </Link>
          </div>
        </aside>
      </div>
    </div>
  );
}
