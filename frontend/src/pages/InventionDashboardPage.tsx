import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  Clock,
  Edit3,
  FilePlus2,
  FileText,
  FolderOpen,
  Loader2,
  Search,
  Trash2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { deleteOrArchiveInvention, listInventions } from "../api/inventionApi";
import { extractApiErrorMessage } from "../api/client";
import { ResearchDeskIllustration } from "../components/MonochromeIllustrations";
import { WorkflowSimulationStrip } from "../components/WorkflowSimulationStrip";
import type { InventionStatus } from "../types/api";

function StatusBadge({ status }: { status: InventionStatus }) {
  const styles: Record<InventionStatus, string> = {
    draft: "border-[#333333] bg-[#191919] text-[#D4D4D4]",
    submitted: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    archived: "border-[#242424] bg-[#121212] text-[#737373]",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium capitalize tracking-wide ${styles[status]}`}
    >
      {status}
    </span>
  );
}

export function InventionDashboardPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | InventionStatus>("all");
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["inventions", statusFilter, search],
    queryFn: () =>
      listInventions({
        status: statusFilter === "all" ? undefined : statusFilter,
        include_archived: statusFilter === "archived",
        q: search.trim() || undefined,
      }),
  });

  const removeMutation = useMutation({
    mutationFn: ({ id, archive }: { id: string; archive: boolean }) =>
      deleteOrArchiveInvention(id, archive),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["inventions"] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Action failed."));
    },
  });

  const items = data?.items ?? [];
  const totalCount = data?.total ?? 0;
  const draftCount = items.filter((i) => i.status === "draft").length;
  const submittedCount = items.filter((i) => i.status === "submitted").length;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#737373]">
            Research Workspace
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-[#F5F5F5]">
            My Inventions
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Manage technical disclosures, uploaded specifications, and prior-art discovery workflows.
          </p>
        </div>
        <Link
          to="/inventions/new"
          className="ipr-btn-primary inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold"
        >
          <FilePlus2 className="h-4 w-4" />
          New Invention
        </Link>
      </div>

      {/* Live API counts bar (never fabricated) */}
      {!isLoading && !isError && data && totalCount > 0 && (
        <div className="mb-5 grid grid-cols-3 gap-3">
          <div className="rounded-xl border border-[#242424] bg-[#111111] px-4 py-3">
            <p className="text-[11px] font-medium uppercase tracking-wider text-[#737373]">
              Total Records
            </p>
            <p className="mt-1 text-xl font-semibold text-[#F5F5F5]">{totalCount}</p>
          </div>
          <div className="rounded-xl border border-[#242424] bg-[#111111] px-4 py-3">
            <p className="text-[11px] font-medium uppercase tracking-wider text-[#737373]">
              Active Drafts
            </p>
            <p className="mt-1 text-xl font-semibold text-[#F5F5F5]">{draftCount}</p>
          </div>
          <div className="rounded-xl border border-[#242424] bg-[#111111] px-4 py-3">
            <p className="text-[11px] font-medium uppercase tracking-wider text-[#737373]">
              Submitted
            </p>
            <p className="mt-1 text-xl font-semibold text-[#C9A66B]">{submittedCount}</p>
          </div>
        </div>
      )}

      <WorkflowSimulationStrip />

      <div className="mb-6 flex flex-col gap-3 rounded-2xl border border-[#292929] bg-[#111111] p-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#737373]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by invention title or technical field..."
            className="w-full rounded-xl border border-[#292929] bg-[#191919] py-2.5 pl-10 pr-3.5 text-sm text-[#F5F5F5] placeholder-[#737373] transition focus:border-[#525252] focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center gap-1 rounded-xl border border-[#242424] bg-[#0C0C0C] p-1">
          {(["all", "draft", "submitted", "archived"] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize transition ${
                statusFilter === status
                  ? "bg-[#F5F5F5] text-[#080808] shadow-sm"
                  : "text-[#A3A3A3] hover:bg-[#191919] hover:text-[#F5F5F5]"
              }`}
            >
              {status}
            </button>
          ))}
        </div>
      </div>

      {(isError || actionError) && (
        <div
          role="alert"
          className="mb-5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {actionError ?? extractApiErrorMessage(error, "Failed to load inventions.")}
        </div>
      )}

      {isLoading ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-[#292929] bg-[#111111] py-16 text-sm text-[#A3A3A3]">
          <Loader2 className="mb-2 h-6 w-6 animate-spin text-[#F5F5F5]" />
          Loading inventions...
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#2E2E2E] bg-[#111111] px-6 py-12 text-center">
          <ResearchDeskIllustration className="mx-auto mb-3 h-24 w-24 opacity-90" />
          <h2 className="text-base font-semibold text-[#F5F5F5]">No inventions found</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-[#A3A3A3]">
            Create a structured disclosure draft or adjust your search criteria to begin prior-art analysis.
          </p>
          <Link
            to="/inventions/new"
            className="ipr-btn-primary mt-5 inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold"
          >
            <FilePlus2 className="h-4 w-4" />
            Create Your First Invention
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {data.items.map((item) => (
            <div
              key={item.invention_id}
              className="group flex flex-col justify-between gap-4 rounded-2xl border border-[#292929] bg-[#111111] p-5 transition duration-150 hover:border-[#3A3A3A] hover:bg-[#141414] sm:flex-row sm:items-center"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link
                    to={`/inventions/${item.invention_id}`}
                    className="truncate text-base font-semibold text-[#F5F5F5] transition group-hover:text-white"
                  >
                    {item.title}
                  </Link>
                  <StatusBadge status={item.status} />
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#A3A3A3]">
                  <span className="font-medium text-[#D4D4D4]">
                    {item.technical_field || "General Technology"}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#737373]">
                    <FileText className="h-3.5 w-3.5 text-[#A3A3A3]" />
                    {item.document_count} document{item.document_count === 1 ? "" : "s"}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#737373]">
                    <Clock className="h-3.5 w-3.5 text-[#737373]" />
                    Updated {new Date(item.updated_at).toLocaleDateString()}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Link
                  to={`/inventions/${item.invention_id}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#F5F5F5] px-3 py-1.5 text-xs font-semibold text-[#080808] transition hover:bg-white"
                >
                  <FolderOpen className="h-3.5 w-3.5" />
                  Open
                </Link>
                <Link
                  to={`/inventions/${item.invention_id}/edit`}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#D4D4D4] transition hover:border-[#333333] hover:bg-[#202020] hover:text-[#F5F5F5]"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  Edit
                </Link>
                {item.status !== "archived" && (
                  <button
                    type="button"
                    onClick={() =>
                      removeMutation.mutate({ id: item.invention_id, archive: true })
                    }
                    disabled={removeMutation.isPending}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-200 transition hover:bg-amber-500/15 disabled:opacity-50"
                  >
                    <Archive className="h-3.5 w-3.5" />
                    Archive
                  </button>
                )}
                <button
                  type="button"
                  onClick={() =>
                    removeMutation.mutate({ id: item.invention_id, archive: false })
                  }
                  disabled={removeMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 transition hover:bg-rose-500/20 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
