import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  Info,
  Loader2,
  ShieldAlert,
  X,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { downloadReportPdf, getReportMetadata } from "../api/reportApi";
import { ReportPreviewSection } from "../types/api";

interface ReportPreviewModalProps {
  reportId: string;
  onClose: () => void;
}

function isSafeHttpUrl(raw: string): boolean {
  return /^https?:\/\/[^\s]+$/i.test(raw.trim());
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function PreviewSectionCard({ section }: { section: ReportPreviewSection }) {
  return (
    <section
      id={`preview-sec-${section.key}`}
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
        <div className="flex items-center gap-2">
          {section.code && (
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-indigo-50 text-xs font-bold text-indigo-700">
              {section.code}
            </span>
          )}
          <h3 className="text-base font-semibold text-slate-900">{section.title}</h3>
        </div>
        {section.available ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
            <CheckCircle2 className="h-3 w-3" />
            Included
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
            <AlertCircle className="h-3 w-3" />
            Not Available
          </span>
        )}
      </div>

      {!section.available ? (
        <div className="mt-3 rounded-lg border border-dashed border-amber-200 bg-amber-50/50 p-3.5 text-xs text-amber-900">
          {section.empty_reason ?? "This section was not available when the report was generated."}
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          {section.summary && (
            <p className="text-sm font-medium text-slate-800">{section.summary}</p>
          )}

          {section.key_values.length > 0 && (
            <dl className="grid gap-2.5 rounded-lg bg-slate-50 p-3.5 sm:grid-cols-2 lg:grid-cols-3">
              {section.key_values.map((kv, idx) => (
                <div key={`${kv.label}-${idx}`}>
                  <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    {kv.label}
                  </dt>
                  <dd className="mt-0.5 break-words text-xs font-medium text-slate-800">
                    {kv.value}
                  </dd>
                </div>
              ))}
            </dl>
          )}

          {section.paragraphs.length > 0 && (
            <div className="space-y-2">
              {section.paragraphs.map((p, idx) => (
                <p key={idx} className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                  {p}
                </p>
              ))}
            </div>
          )}

          {section.bullets.length > 0 && (
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
              {section.bullets.map((b, idx) => (
                <li key={idx}>{b}</li>
              ))}
            </ul>
          )}

          {section.table && section.table.columns.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-100 text-slate-700">
                  <tr>
                    {section.table.columns.map((col, idx) => (
                      <th key={idx} className="px-3 py-2 font-semibold">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white text-slate-700">
                  {section.table.rows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-slate-50/70">
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="max-w-xs break-words px-3 py-2 align-top">
                          {isSafeHttpUrl(cell) ? (
                            <a
                              href={cell}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                            >
                              Link
                              <ExternalLink className="h-3 w-3 shrink-0" />
                            </a>
                          ) : (
                            cell
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export function ReportPreviewModal({ reportId, onClose }: ReportPreviewModalProps) {
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const reportQuery = useQuery({
    queryKey: ["report-preview", reportId],
    queryFn: () => getReportMetadata(reportId),
  });

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const report = reportQuery.data;
  const sections = report?.preview_sections ?? [];

  async function handleDownload() {
    if (!report) return;
    setDownloadError(null);
    setDownloading(true);
    try {
      await downloadReportPdf(report.report_id, report.file_name);
    } catch (err) {
      setDownloadError(extractApiErrorMessage(err, "Failed to download PDF report."));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Report Preview"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#171526]/65 p-3 backdrop-blur-sm sm:p-6"
    >
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#7775E8]/25 bg-[#F8F6FF] shadow-2xl">
        {/* Top bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[#7775E8]/15 bg-white/90 px-5 py-4 backdrop-blur-md">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <FileText className="h-5 w-5 text-indigo-600" />
              <h2 className="truncate text-lg font-bold text-slate-900">
                {report?.report_title ?? "Loading Report Preview..."}
              </h2>
              {report && (
                <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                  v{report.report_version}
                </span>
              )}
            </div>
            {report && (
              <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                {report.invention_title && (
                  <Link
                    to={`/inventions/${report.invention_id}`}
                    onClick={onClose}
                    className="font-medium text-indigo-600 hover:underline"
                  >
                    Invention: {report.invention_title}
                  </Link>
                )}
                <span>{report.page_count ? `${report.page_count} pages` : "PDF"}</span>
                <span>{formatBytes(report.file_size_bytes)}</span>
                <span>Generated: {new Date(report.generated_at).toLocaleString()}</span>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2">
            {report && (
              <button
                type="button"
                disabled={downloading}
                onClick={() => void handleDownload()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {downloading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Download className="h-3.5 w-3.5" />
                )}
                Download PDF
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close preview"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
              Close
            </button>
          </div>
        </header>

        {/* Scrollable body */}
        <div className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-6">
          {downloadError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800"
            >
              {downloadError}
            </div>
          )}

          {reportQuery.isLoading && (
            <div className="flex items-center justify-center gap-2 py-20 text-sm text-slate-500">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
              Loading report preview...
            </div>
          )}

          {reportQuery.isError && (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-800"
            >
              {extractApiErrorMessage(reportQuery.error, "Unable to load report preview.")}
            </div>
          )}

          {report && (
            <>
              {report.preview_mode && report.preview_mode !== "full_snapshot" && (
                <div className="flex items-start gap-2 rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
                  <span>
                    Showing stored metadata summary ({report.preview_mode.replace(/_/g, " ")}).
                    Download the PDF for full formatted pages or generate a fresh report version to
                    capture inline preview sections.
                  </span>
                </div>
              )}

              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <span>{report.legal_disclaimer}</span>
              </div>

              {sections.length > 0 && (
                <nav
                  aria-label="Report sections"
                  className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-3"
                >
                  {sections.map((sec) => (
                    <a
                      key={sec.key}
                      href={`#preview-sec-${sec.key}`}
                      className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                        sec.available
                          ? "bg-slate-100 text-slate-700 hover:bg-indigo-50 hover:text-indigo-700"
                          : "bg-slate-50 text-slate-400 hover:bg-slate-100"
                      }`}
                    >
                      {sec.code ? `${sec.code}. ` : ""}
                      {sec.title}
                    </a>
                  ))}
                </nav>
              )}

              {sections.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
                  No structured sections are stored in this report snapshot. Click{" "}
                  <strong>Download PDF</strong> above to view the file.
                </div>
              ) : (
                <div className="space-y-4">
                  {sections.map((sec) => (
                    <PreviewSectionCard key={sec.key} section={sec} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
