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
  Plus,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { deleteOrArchiveInvention, listInventions } from "../api/inventionApi";
import { extractApiErrorMessage } from "../api/client";
import type { InventionStatus } from "../types/api";

function StatusDot({ status }: { status: InventionStatus }) {
  const styles: Record<InventionStatus, { dot: string; text: string }> = {
    draft: { dot: "bg-[#BBA47A]", text: "text-[#D2C5AE]" },
    submitted: { dot: "bg-emerald-400", text: "text-emerald-300" },
    archived: { dot: "bg-[#737373]", text: "text-[#858585]" },
  };
  const cfg = styles[status];
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium capitalize ${cfg.text}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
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
      void queryClient.invalidateQueries({ queryKey: ["overview-inventions"] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Action failed."));
    },
  });

  const items = data?.items ?? [];
  const totalCount = data?.total ?? 0;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 lg:px-10">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            Your workspace &mdash; {totalCount} record{totalCount === 1 ? "" : "s"}
          </p>
          <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[34px]">
            My Inventions
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Keep ideas, source documents, and research in one considered workspace.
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

      {/* Filter Toolbar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#737373]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search inventions..."
            className="w-full rounded-[10px] border border-[#242424] bg-[#121212] py-2.5 pl-10 pr-3.5 text-sm text-[#F5F5F5] placeholder-[#737373] transition focus:border-[#404040] focus:bg-[#171717] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-[10px] border border-[#242424] bg-[#121212] p-1">
          {(["all", "draft", "submitted", "archived"] as const).map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={`rounded-[7px] px-3 py-1.5 text-xs font-medium capitalize transition ${
                statusFilter === status
                  ? "bg-[#202020] text-[#F5F5F5]"
                  : "text-[#858585] hover:bg-[#171717] hover:text-[#E5E5E5]"
              }`}
            >
              {status}
            </button>
          ))}
        </div>

        {(search || statusFilter !== "all") && (
          <button
            type="button"
            onClick={() => {
              setSearch("");
              setStatusFilter("all");
            }}
            className="inline-flex items-center justify-center gap-1.5 rounded-[10px] border border-[#242424] bg-[#121212] px-3.5 py-2.5 text-xs font-medium text-[#A3A3A3] transition hover:border-[#404040] hover:text-[#F5F5F5]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </button>
        )}
      </div>

      {(isError || actionError) && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {actionError ?? extractApiErrorMessage(error, "Failed to load inventions.")}
        </div>
      )}

      {isLoading ? (
        <div className="flex flex-col items-center justify-center rounded-[14px] border border-[#242424] bg-[#121212] py-16 text-sm text-[#A3A3A3]">
          <Loader2 className="mb-2 h-6 w-6 animate-spin text-[#F5F5F5]" />
          Loading inventions...
        </div>
      ) : !data || items.length === 0 ? (
        <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] px-6 py-14 text-center">
          <FilePlus2 className="mx-auto mb-3 h-8 w-8 text-[#737373]" />
          <h2 className="text-base font-semibold text-[#F5F5F5]">No inventions found</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-[#858585]">
            Create your first invention to begin your research journey or adjust your active
            filters.
          </p>
          <Link
            to="/inventions/new"
            className="mt-5 inline-flex items-center gap-2 rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] transition hover:bg-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Create Your First Invention
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <article
              key={item.invention_id}
              className="ipr-card-interactive group flex flex-col justify-between rounded-[14px] border border-[#242424] bg-[#121212] p-5"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <StatusDot status={item.status} />
                  <span className="font-mono text-[10.5px] text-[#737373]">
                    {item.invention_id.slice(0, 8).toUpperCase()}
                  </span>
                </div>

                <Link
                  to={`/inventions/${item.invention_id}`}
                  className="mt-3 block text-[15px] font-semibold leading-snug text-[#F5F5F5] transition group-hover:text-white"
                >
                  {item.title}
                </Link>

                <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[#858585]">
                  {item.technical_field
                    ? `Technical focus: ${item.technical_field}`
                    : "Structured technical disclosure ready for research analysis."}
                </p>

                <div className="mt-4 flex flex-wrap gap-1.5">
                  <span className="rounded border border-[#242424] bg-[#0D0D0D] px-2 py-0.5 text-[10.5px] text-[#A3A3A3]">
                    {item.technical_field || "General Technology"}
                  </span>
                  {item.keywords?.slice(0, 2).map((kw) => (
                    <span
                      key={kw}
                      className="rounded border border-[#202020] bg-[#0D0D0D] px-2 py-0.5 text-[10.5px] text-[#737373]"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
              </div>

              <div className="mt-5 space-y-3 border-t border-[#202020] pt-3.5">
                <div className="flex items-center justify-between text-[11px] text-[#737373]">
                  <span className="inline-flex items-center gap-1">
                    <FileText className="h-3 w-3 text-[#858585]" />
                    {item.document_count} document{item.document_count === 1 ? "" : "s"}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    Updated {new Date(item.updated_at).toLocaleDateString()}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Link
                    to={`/inventions/${item.invention_id}`}
                    className="inline-flex items-center gap-1 rounded-md bg-[#F5F5F5] px-2.5 py-1 text-[11px] font-semibold text-[#111111] transition-all duration-150 hover:bg-white active:scale-[0.97]"
                  >
                    <FolderOpen className="h-3 w-3" />
                    Open
                  </Link>
                  <Link
                    to={`/inventions/${item.invention_id}/edit`}
                    className="inline-flex items-center gap-1 rounded-md border border-[#292929] bg-[#171717] px-2.5 py-1 text-[11px] font-medium text-[#D4D4D4] transition-all duration-150 hover:border-[#404040] hover:text-[#F5F5F5] active:scale-[0.97]"
                  >
                    <Edit3 className="h-3 w-3" />
                    Edit
                  </Link>
                  {item.status !== "archived" && (
                    <button
                      type="button"
                      onClick={() =>
                        removeMutation.mutate({ id: item.invention_id, archive: true })
                      }
                      disabled={removeMutation.isPending}
                      className="inline-flex items-center gap-1 rounded-md border border-[#292929] bg-[#171717] px-2.5 py-1 text-[11px] font-medium text-[#D2C5AE] transition hover:border-[#BBA47A]/50 disabled:opacity-50"
                    >
                      <Archive className="h-3 w-3" />
                      Archive
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      removeMutation.mutate({ id: item.invention_id, archive: false })
                    }
                    disabled={removeMutation.isPending}
                    className="inline-flex items-center gap-1 rounded-md border border-rose-500/25 bg-rose-500/10 px-2.5 py-1 text-[11px] font-medium text-rose-200 transition hover:bg-rose-500/20 disabled:opacity-50"
                  >
                    <Trash2 className="h-3 w-3" />
                    Delete
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
