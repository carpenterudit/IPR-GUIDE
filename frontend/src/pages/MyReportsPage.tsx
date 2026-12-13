import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileText,
  FolderOpen,
  Loader2,
  Search,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { deleteReport, downloadReportPdf, listMyReports } from "../api/reportApi";
import { ReportPreviewModal } from "../components/ReportPreviewModal";
import { ReportMetadata } from "../types/api";

const PAGE_SIZE = 10;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function MyReportsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [pageIndex, setPageIndex] = useState(0);
  const [previewReportId, setPreviewReportId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const offset = pageIndex * PAGE_SIZE;

  const reportsQuery = useQuery({
    queryKey: ["my-reports", search, offset],
    queryFn: () =>
      listMyReports({
        q: search.trim() || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
  });

  const deleteMutation = useMutation({
    mutationFn: (report: ReportMetadata) => deleteReport(report.report_id),
    onSuccess: (_, deletedReport) => {
      setActionError(null);
      setConfirmDeleteId(null);
      if (previewReportId === deletedReport.report_id) {
        setPreviewReportId(null);
      }
      void queryClient.invalidateQueries({ queryKey: ["my-reports"] });
      void queryClient.invalidateQueries({
        queryKey: ["invention-reports", deletedReport.invention_id],
      });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Failed to delete report."));
    },
  });

  async function handleDownload(report: ReportMetadata) {
    setActionError(null);
    setDownloadingId(report.report_id);
    try {
      await downloadReportPdf(report.report_id, report.file_name);
    } catch (err) {
      setActionError(extractApiErrorMessage(err, "Unable to download PDF report."));
    } finally {
      setDownloadingId(null);
    }
  }

  const data = reportsQuery.data;
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">My Reports</h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Browse, preview in browser, download PDF dossiers, and manage reports generated across
            all your inventions.
          </p>
        </div>

        <div className="rounded-xl border border-[#292929] bg-[#111111] px-4 py-2 text-xs font-semibold text-[#F5F5F5]">
          Total Reports: <strong className="text-[#C9A66B]">{total}</strong>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#292929] bg-[#111111] p-4">
        <div className="relative min-w-[240px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#737373]" />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPageIndex(0);
            }}
            placeholder="Filter by invention title or report title..."
            className="ipr-input w-full rounded-xl py-2 pl-9 pr-3 text-sm"
          />
        </div>

        <div className="flex items-center gap-2 text-xs text-[#A3A3A3]">
          <ShieldAlert className="h-4 w-4 text-[#C9A66B]" />
          Preliminary research dossiers only — not legal advice.
        </div>
      </div>

      {(reportsQuery.isError || actionError) && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {actionError ?? extractApiErrorMessage(reportsQuery.error, "Failed to load reports.")}
        </div>
      )}

      {reportsQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 rounded-2xl border border-[#292929] bg-[#111111] py-14 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Loading your generated reports...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#2E2E2E] bg-[#111111] p-12 text-center">
          <FolderOpen className="mx-auto h-10 w-10 text-[#525252]" />
          <h2 className="mt-3 text-base font-semibold text-[#F5F5F5]">No Reports Found</h2>
          <p className="mx-auto mt-1 max-w-md text-sm text-[#A3A3A3]">
            {search.trim()
              ? "No reports match your current title filter."
              : "Generate a PDF research report inside any invention workspace to view and download it here."}
          </p>
          <Link
            to="/inventions"
            className="ipr-btn-primary mt-4 inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold"
          >
            <FileText className="h-4 w-4" />
            Go to My Inventions
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((rep) => (
            <article
              key={rep.report_id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#292929] bg-[#111111] p-5 transition hover:border-[#3A3A3A]"
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded border border-[#333333] bg-[#191919] px-2 py-0.5 text-xs font-semibold text-[#C9A66B]">
                    v{rep.report_version}
                  </span>
                  <h2 className="truncate text-base font-semibold text-[#F5F5F5]">
                    {rep.report_title}
                  </h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize ${
                      rep.generation_status === "completed"
                        ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                        : rep.generation_status === "failed"
                        ? "border border-rose-500/30 bg-rose-500/10 text-rose-300"
                        : "border border-[#292929] bg-[#191919] text-[#A3A3A3]"
                    }`}
                  >
                    {rep.generation_status}
                  </span>
                </div>

                <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#A3A3A3]">
                  <Link
                    to={`/inventions/${rep.invention_id}`}
                    className="font-medium text-[#F5F5F5] hover:underline"
                  >
                    Invention: {rep.invention_title ?? rep.invention_id}
                  </Link>
                  <span>{rep.page_count ? `${rep.page_count} pages` : "PDF"}</span>
                  <span>{formatBytes(rep.file_size_bytes)}</span>
                  <span>Generated: {new Date(rep.generated_at).toLocaleString()}</span>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPreviewReportId(rep.report_id)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020]"
                >
                  <Eye className="h-3.5 w-3.5" />
                  Preview
                </button>

                <button
                  type="button"
                  disabled={downloadingId === rep.report_id || rep.generation_status !== "completed"}
                  onClick={() => void handleDownload(rep)}
                  className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold disabled:opacity-50"
                >
                  {downloadingId === rep.report_id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Download className="h-3.5 w-3.5" />
                  )}
                  Download PDF
                </button>

                {confirmDeleteId === rep.report_id ? (
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={deleteMutation.isPending}
                      onClick={() => deleteMutation.mutate(rep)}
                      className="rounded-xl bg-rose-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                    >
                      Confirm Delete
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(null)}
                      className="rounded-xl border border-[#292929] bg-[#171717] px-2.5 py-1.5 text-xs font-medium text-[#A3A3A3] hover:bg-[#202020]"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDeleteId(rep.report_id)}
                    className="inline-flex items-center gap-1 rounded-xl border border-rose-500/25 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {total > PAGE_SIZE && (
        <div className="flex items-center justify-between rounded-2xl border border-[#292929] bg-[#111111] px-4 py-3 text-xs">
          <button
            type="button"
            disabled={pageIndex <= 0}
            onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
            className="inline-flex items-center gap-1 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
          >
            <ChevronLeft className="h-4 w-4" />
            Previous
          </button>
          <span className="text-[#A3A3A3]">
            Page {pageIndex + 1} of {totalPages}
          </span>
          <button
            type="button"
            disabled={offset + items.length >= total}
            onClick={() => setPageIndex((p) => p + 1)}
            className="inline-flex items-center gap-1 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
          >
            Next
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}

      {previewReportId && (
        <ReportPreviewModal
          reportId={previewReportId}
          onClose={() => setPreviewReportId(null)}
        />
      )}
    </div>
  );
}
