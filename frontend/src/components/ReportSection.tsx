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
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Preliminary IPR Research PDF Reports
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Generate, store privately, and download a structured multi-page A4 PDF dossier covering all
            completed research stages.
          </p>
        </div>

        <button
          type="button"
          disabled={generateMutation.isPending}
          onClick={() => generateMutation.mutate()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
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
      <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-slate-700">
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={includeUrls}
            onChange={(e) => setIncludeUrls(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Include clickable reference URLs
        </label>
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={forceRegenerate}
            onChange={(e) => setForceRegenerate(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Create new version even if data is unchanged
        </label>
      </div>

      {/* Section availability matrix */}
      <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
        <div className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          Included Report Sections Status
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          {stageBadges.map((s) => (
            <span
              key={s.label}
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                s.available
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-amber-200 bg-amber-50 text-amber-800"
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
          <p className="mt-2 text-[11px] text-slate-600">
            Uncompleted stages will be clearly labeled <strong>&ldquo;Not performed / Not available&rdquo;</strong>{" "}
            inside the generated PDF rather than inventing content.
          </p>
        )}
      </div>

      {/* Non-legal disclaimer */}
      <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <span>
          Generated PDF reports are private to your account and intended solely for preliminary
          research and discussion with an IPR professional — not legal advice.
        </span>
      </div>

      {/* Success notification */}
      {successReport && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 shrink-0 text-emerald-700" />
            <span>
              {successReport.duplicate_reused
                ? `Reused unchanged PDF report v${successReport.report_version} (${successReport.page_count ?? "?"} pages).`
                : `Generated PDF report v${successReport.report_version} (${successReport.page_count ?? "?"} pages, ${formatBytes(successReport.file_size_bytes)}).`}
            </span>
          </div>
          <button
            type="button"
            onClick={() => void handleDownload(successReport)}
            className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-800"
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
          className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-sm text-rose-800"
        >
          <span>{actionError}</span>
          <button
            type="button"
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
            className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      {/* Report history */}
      <div className="mt-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Generated Reports History ({reports.length})
        </h3>

        {reportsQuery.isLoading && (
          <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
            Loading saved reports...
          </div>
        )}

        {!reportsQuery.isLoading && reports.length === 0 && (
          <div className="mt-3 rounded-lg border border-dashed border-slate-300 p-5 text-center text-sm text-slate-500">
            No PDF reports have been generated for this invention yet. Click{" "}
            <strong>Generate PDF Report</strong> above to create your first structured dossier.
          </div>
        )}

        {reports.length > 0 && (
          <div className="mt-3 space-y-2.5">
            {reports.map((rep) => (
              <div
                key={rep.report_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3.5"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800">
                      v{rep.report_version}
                    </span>
                    <span className="truncate font-medium text-slate-900">{rep.file_name}</span>
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium capitalize text-emerald-800">
                      {rep.generation_status}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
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
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Eye className="h-3.5 w-3.5" />
                    Preview
                  </button>

                  <button
                    type="button"
                    disabled={downloadingId === rep.report_id}
                    onClick={() => void handleDownload(rep)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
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
                        className="rounded-lg bg-rose-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-50"
                      >
                        Confirm Delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(rep.report_id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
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
