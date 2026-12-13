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
  Plus,
  Search,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { deleteReport, downloadReportPdf, listMyReports } from "../api/reportApi";
import { ReportPreviewModal } from "../components/ReportPreviewModal";
import { ResearchHero } from "../components/ResearchHero";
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
  const latestReport = items[0] ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-7 px-4 py-8 sm:px-6 lg:px-10">
      {/* Page Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            Your research output &mdash; {total} report{total === 1 ? "" : "s"}
          </p>
          <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[34px]">
            My Reports
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Collected views of research prepared in your workspace. Preview in-browser on crisp
            document paper or download PDFs.
          </p>
        </div>

        <Link
          to="/inventions"
          className="inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-white hover:shadow-md active:translate-y-0 active:scale-[0.98]"
        >
          <Plus className="h-3.5 w-3.5" />
          Generate from invention
        </Link>
      </div>

      {/* Editorial Reports Hero */}
      <ResearchHero
        eyebrow="RESEARCH, MADE REVIEWABLE"
        title="Keep the thread"
        italicTitle="from question to source."
        description="Reports bring your research material into a single, readable brief for your own review."
        actionLabel={latestReport ? "Preview latest report" : "Open inventions"}
        onAction={latestReport ? () => setPreviewReportId(latestReport.report_id) : undefined}
        actionTo={latestReport ? undefined : "/inventions"}
        imageSrc="/images/ipr/reports-editorial-cover.webp"
        imageAlt="Editorial dark hardcover research dossier booklet beside patent drawing sheets"
        rightSlot={
          latestReport ? (
            <div className="w-56 rounded-lg border border-[#333333] bg-[#141414]/90 p-4 backdrop-blur-sm">
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#BBA47A]">
                Latest Brief · v{latestReport.report_version}
              </p>
              <p className="mt-2 text-sm font-semibold leading-snug text-[#F5F5F5]">
                Ready for review
              </p>
              <p className="mt-2 text-[11px] text-[#858585]">
                {latestReport.page_count ? `${latestReport.page_count} pages` : "PDF dossier"} &middot;{" "}
                {new Date(latestReport.generated_at).toLocaleDateString()}
              </p>
            </div>
          ) : undefined
        }
      />

      {/* Saved Reports Filter & Disclaimer */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#737373]">
              Saved reports
            </p>
            <h2 className="mt-0.5 text-lg font-semibold text-[#F5F5F5]">Recent reports</h2>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative min-w-[240px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#737373]" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPageIndex(0);
                }}
                placeholder="Filter by invention title or report title..."
                className="w-full rounded-lg border border-[#242424] bg-[#121212] py-2 pl-9 pr-3 text-xs text-[#F5F5F5] placeholder-[#737373] transition focus:border-[#404040] focus:outline-none"
              />
            </div>

            <span className="inline-flex items-center gap-1.5 text-xs text-[#858585]">
              <ShieldAlert className="h-3.5 w-3.5 text-[#BBA47A]" />
              Preliminary research dossiers only &mdash; not legal advice.
            </span>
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
          <div className="flex items-center justify-center gap-2 rounded-[14px] border border-[#242424] bg-[#121212] py-14 text-sm text-[#A3A3A3]">
            <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
            Loading your generated reports...
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] p-12 text-center">
            <FolderOpen className="mx-auto h-9 w-9 text-[#525252]" />
            <h3 className="mt-3 text-base font-semibold text-[#F5F5F5]">No Reports Found</h3>
            <p className="mx-auto mt-1 max-w-md text-sm text-[#858585]">
              {search.trim()
                ? "No reports match your current title filter."
                : "Generate a PDF research report inside any invention workspace to view and download it here."}
            </p>
            <Link
              to="/inventions"
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] transition hover:bg-white"
            >
              <FileText className="h-3.5 w-3.5" />
              Go to My Inventions
            </Link>
          </div>
        ) : (
          <div className="divide-y divide-[#202020] rounded-[14px] border border-[#242424] bg-[#121212]">
            {items.map((rep) => (
              <article
                key={rep.report_id}
                className="ipr-row-interactive flex flex-wrap items-center justify-between gap-4 p-5 first:rounded-t-[14px] last:rounded-b-[14px]"
              >
                <div className="flex min-w-0 flex-1 items-start gap-3.5">
                  <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#242424] bg-[#0D0D0D]">
                    <FileText className="h-4 w-4 text-[#BBA47A]" />
                  </span>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate text-sm font-semibold text-[#F5F5F5]">
                        {rep.report_title}
                      </h3>
                      <span className="rounded border border-[#292929] bg-[#191919] px-1.5 py-0.5 font-mono text-[10.5px] font-semibold text-[#BBA47A]">
                        v{rep.report_version}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium capitalize ${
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

                    <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#858585]">
                      <Link
                        to={`/inventions/${rep.invention_id}`}
                        className="font-medium text-[#D4D4D4] hover:underline"
                      >
                        Invention: {rep.invention_title ?? rep.invention_id}
                      </Link>
                      <span>{rep.page_count ? `${rep.page_count} pages` : "PDF"}</span>
                      <span>{formatBytes(rep.file_size_bytes)}</span>
                      <span>Generated {new Date(rep.generated_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setPreviewReportId(rep.report_id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] transition-all duration-150 hover:bg-[#202020] active:scale-[0.97]"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview
                  </button>

                  <button
                    type="button"
                    disabled={
                      downloadingId === rep.report_id || rep.generation_status !== "completed"
                    }
                    onClick={() => void handleDownload(rep)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#F5F5F5] px-3 py-1.5 text-xs font-semibold text-[#111111] transition-all duration-150 hover:bg-white active:scale-[0.97] disabled:opacity-50"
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
                        className="rounded-lg bg-rose-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                      >
                        Confirm Delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1.5 text-xs font-medium text-[#A3A3A3] hover:bg-[#202020]"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(rep.report_id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-500/25 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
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
          <div className="flex items-center justify-between border-t border-[#202020] pt-4 text-xs">
            <button
              type="button"
              disabled={pageIndex <= 0}
              onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              <ChevronLeft className="h-4 w-4" />
              Previous
            </button>
            <span className="text-[#858585]">
              Page {pageIndex + 1} of {totalPages}
            </span>
            <button
              type="button"
              disabled={offset + items.length >= total}
              onClick={() => setPageIndex((p) => p + 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {previewReportId && (
        <ReportPreviewModal
          reportId={previewReportId}
          onClose={() => setPreviewReportId(null)}
        />
      )}
    </div>
  );
}
