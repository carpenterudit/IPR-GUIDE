import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  FilePlus2,
  FileText,
  FolderOpen,
  Loader2,
  Pencil,
  Search,
  Trash2,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { deleteOrArchiveInvention, listInventions } from "../api/inventionApi";
import { WorkflowSimulationStrip } from "../components/WorkflowSimulationStrip";
import { InventionStatus } from "../types/api";

function StatusPill({ status }: { status: InventionStatus }) {
  const styles: Record<InventionStatus, string> = {
    draft: "border-amber-200/90 bg-amber-50/90 text-amber-800",
    submitted: "border-emerald-200/90 bg-emerald-50/90 text-emerald-800",
    archived: "border-slate-200/90 bg-slate-100/90 text-slate-600",
  };
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${styles[status]}`}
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

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-[#171526] sm:text-3xl">
            My Inventions
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage your invention drafts, submissions, and supporting technical documents.
          </p>
        </div>

        <Link
          to="/inventions/new"
          className="ipr-btn-gradient inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold"
        >
          <FilePlus2 className="h-4 w-4" />
          New Invention
        </Link>
      </div>

      <WorkflowSimulationStrip />

      <div className="ipr-glass flex flex-wrap items-center gap-3 rounded-2xl p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#7775E8]" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by invention title or technical field..."
            className="ipr-input w-full rounded-xl py-2 pl-9 pr-3 text-sm"
          />
        </div>

        <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-[#27264D]/5 p-1">
          {(["all", "draft", "submitted", "archived"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold capitalize transition ${
                statusFilter === tab
                  ? "bg-gradient-to-r from-[#7775E8] to-[#478BFA] text-white shadow-sm"
                  : "text-slate-600 hover:bg-white/80 hover:text-[#27264D]"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {(isError || actionError) && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-sm text-rose-800 shadow-sm"
        >
          {actionError ?? extractApiErrorMessage(error, "Failed to load inventions.")}
        </div>
      )}

      {isLoading ? (
        <div className="ipr-glass-card flex items-center justify-center gap-2 rounded-2xl py-14 text-sm text-slate-600">
          <Loader2 className="h-5 w-5 animate-spin text-[#7775E8]" />
          Loading inventions...
        </div>
      ) : data && data.items.length === 0 ? (
        <div className="ipr-glass rounded-2xl border-dashed border-[#7775E8]/35 p-12 text-center">
          <FolderOpen className="mx-auto h-11 w-11 text-[#7775E8]/70" />
          <h2 className="mt-3 text-base font-semibold text-[#171526]">
            No inventions found
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Start by creating an invention draft and uploading supporting PDF, DOCX, or TXT files.
          </p>
          <Link
            to="/inventions/new"
            className="ipr-btn-gradient mt-4 inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold"
          >
            <FilePlus2 className="h-4 w-4" />
            Create Your First Invention
          </Link>
        </div>
      ) : (
        <div className="grid gap-4">
          {data?.items.map((item) => (
            <article
              key={item.invention_id}
              className="ipr-glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5 transition duration-200 hover:border-[#7775E8]/40 hover:shadow-glass"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link
                    to={`/inventions/${item.invention_id}`}
                    className="truncate text-base font-bold text-[#171526] transition hover:text-[#6555D9]"
                  >
                    {item.title}
                  </Link>
                  <StatusPill status={item.status} />
                </div>

                <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                  {item.technical_field && (
                    <span className="rounded-md bg-[#7775E8]/10 px-2 py-0.5 font-medium text-[#27264D]">
                      Field: {item.technical_field}
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1">
                    <FileText className="h-3.5 w-3.5 text-[#478BFA]" />
                    {item.document_count} document(s)
                  </span>
                  <span>Updated {new Date(item.updated_at).toLocaleDateString()}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Link
                  to={`/inventions/${item.invention_id}`}
                  className="rounded-xl border border-[#7775E8]/25 bg-white/85 px-3 py-1.5 text-xs font-semibold text-[#6555D9] transition hover:border-[#7775E8] hover:bg-[#7775E8]/10"
                >
                  Open
                </Link>
                <Link
                  to={`/inventions/${item.invention_id}/edit`}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white/85 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Edit
                </Link>
                {item.status !== "archived" && (
                  <button
                    type="button"
                    disabled={removeMutation.isPending}
                    onClick={() =>
                      removeMutation.mutate({ id: item.invention_id, archive: true })
                    }
                    className="inline-flex items-center gap-1 rounded-xl border border-amber-200/90 bg-amber-50/75 px-3 py-1.5 text-xs font-semibold text-amber-800 transition hover:bg-amber-100/80"
                  >
                    <Archive className="h-3.5 w-3.5" />
                    Archive
                  </button>
                )}
                <button
                  type="button"
                  disabled={removeMutation.isPending}
                  onClick={() =>
                    removeMutation.mutate({ id: item.invention_id, archive: false })
                  }
                  className="inline-flex items-center gap-1 rounded-xl border border-rose-200/90 bg-rose-50/75 px-3 py-1.5 text-xs font-semibold text-rose-700 transition hover:bg-rose-100/80"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
