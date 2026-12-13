import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Info,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { ReportPreviewModal } from "./ReportPreviewModal";
import { listInventionAnalyses } from "../api/analysisApi";
import { extractApiErrorMessage } from "../api/client";
import {
  listInventionComparisons,
  listInventionGaps,
  listInventionRecommendations,
} from "../api/comparisonApi";
import { listInventionSearchRuns } from "../api/discoveryApi";
import {
  deleteReport,
  downloadReportPdf,
  generateInventionReport,
  listInventionReports,
} from "../api/reportApi";
import { ReportMetadata } from "../types/api";

interface ReportSectionProps {
  inventionId: string;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function ReportSection({ inventionId }: ReportSectionProps) {
  const queryClient = useQueryClient();
  const [includeUrls, setIncludeUrls] = useState(true);
  const [forceRegenerate, setForceRegenerate] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [successReport, setSuccessReport] = useState<ReportMetadata | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [previewReportId, setPreviewReportId] = useState<string | null>(null);

  const reportsQuery = useQuery({
    queryKey: ["invention-reports", inventionId],
    queryFn: () => listInventionReports(inventionId),
  });

  // Read live availability of upstream stages to communicate honestly what will appear in PDF
  const analysesQuery = useQuery({
    queryKey: ["invention-analyses", inventionId],
    queryFn: () => listInventionAnalyses(inventionId),
  });
  const searchRunsQuery = useQuery({
    queryKey: ["invention-search-runs", inventionId],
    queryFn: () => listInventionSearchRuns(inventionId),
  });
  const comparisonsQuery = useQuery({
    queryKey: ["invention-comparisons", inventionId],
    queryFn: () => listInventionComparisons(inventionId),
  });
  const gapsQuery = useQuery({
    queryKey: ["invention-gaps", inventionId],
    queryFn: () => listInventionGaps(inventionId),
  });
  const recsQuery = useQuery({
    queryKey: ["invention-recommendations", inventionId],
    queryFn: () => listInventionRecommendations(inventionId),
  });

  const hasAnalysis = (analysesQuery.data?.items ?? []).some((a) => a.status === "completed");
  const hasDiscovery = (searchRunsQuery.data?.items ?? []).length > 0;
  const hasComparisons = (comparisonsQuery.data?.items ?? []).length > 0;
  const hasGaps = (gapsQuery.data?.items ?? []).length > 0;
  const hasRecs = (recsQuery.data?.items ?? []).length > 0;

  const generateMutation = useMutation({
    mutationFn: () =>
      generateInventionReport(inventionId, {
        force_regenerate: forceRegenerate,
        include_appendix_urls: includeUrls,
      }),
    onSuccess: (report) => {
      setActionError(null);
      setSuccessReport(report);
      void queryClient.invalidateQueries({ queryKey: ["invention-reports", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["my-reports"] });
    },
    onError: (err) => {
      setSuccessReport(null);
      setActionError(extractApiErrorMessage(err, "Failed to generate PDF report."));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (reportId: string) => deleteReport(reportId),
    onSuccess: (_, deletedId) => {
      setConfirmDeleteId(null);
      setActionError(null);
      if (previewReportId === deletedId) {
        setPreviewReportId(null);
      }
      void queryClient.invalidateQueries({ queryKey: ["invention-reports", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["my-reports"] });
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

  const reports = reportsQuery.data?.items ?? [];

  const stageBadges = [
    { label: "Cover & Executive Summary", available: true },
    { label: "Invention Details", available: true },
    { label: "AI Feature Analysis", available: hasAnalysis },
    { label: "Prior-Art Discovery", available: hasDiscovery },
    { label: "Similarity Comparison", available: hasComparisons },
    { label: "Technical Gaps", available: hasGaps },
    { label: "Recommendations", available: hasRecs },
    { label: "Methodology, References & Disclaimer", available: true },
  ];

  return (
    <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">
            Preliminary IPR Research PDF Reports
          </h2>
          <p className="mt-1 text-xs text-[#737373]">
            Generate, store privately, and download a structured multi-page A4 PDF dossier covering all
            completed research stages.
          </p>
        </div>

        <button
          type="button"
          disabled={generateMutation.isPending}
          onClick={() => generateMutation.mutate()}
          className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
        >
          {generateMutation.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <FileText className="h-4 w-4" />
          )}
          {generateMutation.isPending ? "Generating PDF..." : "Generate PDF Report"}
        </button>
      </div>

      {/* Options */}
      <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-[#D4D4D4]">
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={includeUrls}
            onChange={(e) => setIncludeUrls(e.target.checked)}
            className="rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          Include clickable reference URLs
        </label>
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={forceRegenerate}
            onChange={(e) => setForceRegenerate(e.target.checked)}
            className="rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          Create new version even if data is unchanged
        </label>
      </div>

      {/* Section availability matrix */}
      <div className="mt-4 rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
        <div className="text-xs font-semibold uppercase tracking-wide text-[#A3A3A3]">
          Included Report Sections Status
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          {stageBadges.map((s) => (
            <span
              key={s.label}
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                s.available
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/30 bg-amber-500/10 text-amber-200"
              }`}
            >
              {s.available ? (
                <CheckCircle2 className="h-3 w-3" />
              ) : (
                <AlertTriangle className="h-3 w-3" />
              )}
              {s.label}: {s.available ? "Ready" : "Marked Unavailable"}
            </span>
          ))}
        </div>
        {(!hasAnalysis || !hasDiscovery || !hasComparisons) && (
          <p className="mt-2 text-[11px] text-[#A3A3A3]">
            Uncompleted stages will be clearly labeled <strong>&ldquo;Not performed / Not available&rdquo;</strong>{" "}
            inside the generated PDF rather than inventing content.
          </p>
        )}
      </div>

      {/* Non-legal disclaimer */}
      <div className="mt-3 flex items-start gap-2 rounded-xl border border-[#292929] bg-[#141414] px-3.5 py-2.5 text-xs text-[#A3A3A3]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
        <span>
          Generated PDF reports are private to your account and intended solely for preliminary
          research and discussion with an IPR professional — not legal advice.
        </span>
      </div>

      {/* Success notification */}
      {successReport && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>
              {successReport.duplicate_reused
                ? `Reused unchanged PDF report v${successReport.report_version} (${successReport.page_count ?? "?"} pages).`
                : `Generated PDF report v${successReport.report_version} (${successReport.page_count ?? "?"} pages, ${formatBytes(successReport.file_size_bytes)}).`}
            </span>
          </div>
          <button
            type="button"
            onClick={() => void handleDownload(successReport)}
            className="inline-flex items-center gap-1 rounded-lg bg-[#F5F5F5] px-2.5 py-1 text-xs font-semibold text-[#080808] hover:bg-white"
          >
            <Download className="h-3.5 w-3.5" />
            Download PDF
          </button>
        </div>
      )}

      {/* Error with Retry button */}
      {actionError && (
        <div
          role="alert"
          className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
        >
          <span>{actionError}</span>
          <button
            type="button"
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
            className="inline-flex items-center gap-1 rounded-lg border border-rose-400/30 bg-[#191919] px-2.5 py-1 text-xs font-medium text-rose-200 hover:bg-[#242424]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      {/* Report history */}
      <div className="mt-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
          Generated Reports History ({reports.length})
        </h3>

        {reportsQuery.isLoading && (
          <div className="mt-3 flex items-center gap-2 text-xs text-[#A3A3A3]">
            <Loader2 className="h-4 w-4 animate-spin text-[#F5F5F5]" />
            Loading saved reports...
          </div>
        )}

        {!reportsQuery.isLoading && reports.length === 0 && (
          <div className="mt-3 rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-5 text-center text-sm text-[#A3A3A3]">
            No PDF reports have been generated for this invention yet. Click{" "}
            <strong>Generate PDF Report</strong> above to create your first structured dossier.
          </div>
        )}

        {reports.length > 0 && (
          <div className="mt-3 space-y-2.5">
            {reports.map((rep) => (
              <div
                key={rep.report_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-xs font-semibold text-[#C9A66B]">
                      v{rep.report_version}
                    </span>
                    <span className="truncate font-medium text-[#F5F5F5]">{rep.file_name}</span>
                    <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium capitalize text-emerald-300">
                      {rep.generation_status}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#737373]">
                    <span>{rep.page_count ? `${rep.page_count} pages` : "PDF"}</span>
                    <span>{formatBytes(rep.file_size_bytes)}</span>
                    <span>Generated: {new Date(rep.generated_at).toLocaleString()}</span>
                    {rep.sha256_checksum && (
                      <span>SHA-256: {rep.sha256_checksum.slice(0, 12)}...</span>
                    )}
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
                    disabled={downloadingId === rep.report_id}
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
                        onClick={() => deleteMutation.mutate(rep.report_id)}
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
              </div>
            ))}
          </div>
        )}
      </div>

      {previewReportId && (
        <ReportPreviewModal
          reportId={previewReportId}
          onClose={() => setPreviewReportId(null)}
        />
      )}
    </section>
  );
}
