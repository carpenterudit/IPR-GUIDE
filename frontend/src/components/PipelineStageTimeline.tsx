import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  Loader2,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  SkipForward,
  XCircle,
} from "lucide-react";
import { PipelineStatusResponse } from "../types/api";

export interface PipelineStageDefinition {
  key: string;
  label: string;
  targetPercent: number;
  optionalReport?: boolean;
}

export const PIPELINE_STAGE_DEFINITIONS: PipelineStageDefinition[] = [
  { key: "validating_documents", label: "Validating Documents", targetPercent: 10 },
  { key: "extracting_features", label: "Extracting Features", targetPercent: 30 },
  { key: "discovering_prior_art", label: "Discovering Prior Art", targetPercent: 50 },
  { key: "comparing_results", label: "Comparing & Detecting Gaps", targetPercent: 75 },
  {
    key: "generating_report",
    label: "Generating PDF Report",
    targetPercent: 90,
    optionalReport: true,
  },
  { key: "completed", label: "Completed", targetPercent: 100 },
];

export const TERMINAL_PIPELINE_STATUSES = new Set([
  "completed",
  "completed_with_warnings",
  "failed",
]);

export function isTerminalPipelineStatus(status?: string | null): boolean {
  return Boolean(status && TERMINAL_PIPELINE_STATUSES.has(status));
}

export function formatPipelineStageLabel(stage?: string | null): string {
  if (!stage) return "Queued";
  const found = PIPELINE_STAGE_DEFINITIONS.find((item) => item.key === stage);
  if (found) return found.label;
  if (stage === "queued") return "Queued";
  if (stage === "failed") return "Failed";
  return stage.replace(/_/g, " ");
}

export function PipelineStatusBadge({ status }: { status: string }) {
  if (status === "completed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Completed
      </span>
    );
  }
  if (status === "completed_with_warnings") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-semibold text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5" />
        Completed with Warnings
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-xs font-semibold text-rose-300">
        <XCircle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#333333] bg-[#191919] px-2.5 py-0.5 text-xs font-semibold text-[#C9A66B]">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Processing
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs font-semibold text-[#A3A3A3]">
      <Clock className="h-3.5 w-3.5" />
      {status === "queued" ? "Queued" : status}
    </span>
  );
}

function summarizeStageMeta(stageKey: string, metaRaw: unknown): string | null {
  if (!metaRaw || typeof metaRaw !== "object") return null;
  const meta = metaRaw as Record<string, unknown>;
  const reusedTag = meta.reused_on_retry === true ? " (reused)" : "";

  if (stageKey === "validating_documents") {
    const docs = typeof meta.completed_documents === "number" ? meta.completed_documents : 0;
    const failed = typeof meta.failed_documents === "number" ? meta.failed_documents : 0;
    return `${docs} ready document(s)${failed > 0 ? `, ${failed} failed` : ""}${reusedTag}`;
  }
  if (stageKey === "extracting_features") {
    const count = typeof meta.feature_count === "number" ? meta.feature_count : 0;
    const method = typeof meta.extraction_method === "string" ? meta.extraction_method : "extracted";
    return `${count} features (${method})${reusedTag}`;
  }
  if (stageKey === "discovering_prior_art") {
    const count = typeof meta.total_sources_found === "number" ? meta.total_sources_found : 0;
    return `${count} sources found${reusedTag}`;
  }
  if (stageKey === "comparing_results") {
    const comp = typeof meta.comparison_count === "number" ? meta.comparison_count : 0;
    const gaps = typeof meta.gap_count === "number" ? meta.gap_count : 0;
    return `${comp} comparisons, ${gaps} gaps${reusedTag}`;
  }
  if (stageKey === "generating_report") {
    if (meta.status === "skipped") return "Skipped (PDF generation disabled)";
    const ver = typeof meta.report_version === "number" ? `v${meta.report_version}` : "";
    const pages = typeof meta.page_count === "number" ? `${meta.page_count} pages` : "";
    return [ver, pages].filter(Boolean).join(" · ") || "Generated";
  }
  return null;
}

interface PipelineStageTimelineProps {
  pipeline: PipelineStatusResponse;
  executionNote?: string | null;
  pollingWarning?: string | null;
  retryInfoBanner?: string | null;
  isRetrying?: boolean;
  isRefreshing?: boolean;
  onRetry?: () => void;
  onRefreshStatus?: () => void;
}

export function PipelineStageTimeline({
  pipeline,
  executionNote,
  pollingWarning,
  retryInfoBanner,
  isRetrying = false,
  isRefreshing = false,
  onRetry,
  onRefreshStatus,
}: PipelineStageTimelineProps) {
  const progress = Math.min(100, Math.max(0, pipeline.progress_percent ?? 0));
  const completedSet = new Set(pipeline.completed_stages ?? []);
  const stageResults = pipeline.stage_results ?? {};
  const canRetry =
    pipeline.status === "failed" &&
    pipeline.execution_mode === "pipeline" &&
    Boolean(onRetry);

  return (
    <div className="space-y-4 rounded-2xl border border-[#292929] bg-[#0D0D0D] p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <PipelineStatusBadge status={pipeline.status} />
          <span className="text-sm font-medium text-[#F5F5F5]">
            Stage: {formatPipelineStageLabel(pipeline.current_stage)}
          </span>
          <span className="rounded border border-[#292929] bg-[#171717] px-2 py-0.5 font-mono text-xs text-[#A3A3A3]">
            {progress}%
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs text-[#737373]">
          <span>Updated {new Date(pipeline.updated_at).toLocaleString()}</span>
          {onRefreshStatus && (
            <button
              type="button"
              onClick={onRefreshStatus}
              disabled={isRefreshing}
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-60"
            >
              <RefreshCw className={`h-3 w-3 ${isRefreshing ? "animate-spin" : ""}`} />
              Refresh Status
            </button>
          )}
          {canRetry && (
            <button
              type="button"
              onClick={onRetry}
              disabled={isRetrying}
              className="inline-flex items-center gap-1.5 rounded-md bg-rose-600 px-3 py-1 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
            >
              {isRetrying ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RotateCcw className="h-3.5 w-3.5" />
              )}
              {isRetrying ? "Retrying..." : "Retry Failed Pipeline"}
            </button>
          )}
        </div>
      </div>

      <div
        role="progressbar"
        aria-label="Unified analysis pipeline progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
        className="h-2.5 w-full overflow-hidden rounded-full bg-[#1C1C1C]"
      >
        <div
          className={`h-full rounded-full transition-all duration-300 ${
            pipeline.status === "failed"
              ? "bg-rose-500"
              : pipeline.status === "completed_with_warnings"
                ? "bg-[#C9A66B]"
                : pipeline.status === "completed"
                  ? "bg-emerald-400"
                  : "bg-[#F5F5F5]"
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>

      {executionNote && (
        <p className="text-xs text-[#A3A3A3]">{executionNote}</p>
      )}

      {retryInfoBanner && (
        <div className="flex items-start gap-2 rounded-xl border border-[#292929] bg-[#141414] p-2.5 text-xs text-[#D4D4D4]">
          <Info className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{retryInfoBanner}</span>
        </div>
      )}

      {pollingWarning && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-xl border border-amber-500/25 bg-amber-500/10 p-2.5 text-xs text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{pollingWarning}</span>
        </div>
      )}

      {pipeline.error_message && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <div className="font-semibold">Pipeline execution failed</div>
            <div>{pipeline.error_message}</div>
          </div>
        </div>
      )}

      {pipeline.warnings && pipeline.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-xs text-amber-200">
          <div className="mb-1 flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            Pipeline Warnings ({pipeline.warnings.length})
          </div>
          <ul className="list-disc space-y-0.5 pl-4">
            {pipeline.warnings.map((warn, idx) => (
              <li key={idx}>{warn}</li>
            ))}
          </ul>
        </div>
      )}

      <ol className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {PIPELINE_STAGE_DEFINITIONS.map((stage) => {
          const isSkippedReport =
            stage.optionalReport &&
            (!pipeline.generate_report ||
              (stageResults.generating_report as Record<string, unknown> | undefined)?.status ===
                "skipped");

          const isFailed =
            pipeline.status === "failed" && pipeline.current_stage === stage.key;
          const isCompleted =
            completedSet.has(stage.key) ||
            (stage.key === "completed" &&
              (pipeline.status === "completed" ||
                pipeline.status === "completed_with_warnings"));
          const isActive =
            !isCompleted &&
            !isFailed &&
            !isSkippedReport &&
            pipeline.status === "processing" &&
            pipeline.current_stage === stage.key;

          const summaryText = summarizeStageMeta(stage.key, stageResults[stage.key]);

          return (
            <li
              key={stage.key}
              className={`rounded-md border p-2.5 text-xs ${
                isFailed
                  ? "border-rose-500/30 bg-rose-500/10 text-rose-200"
                  : isCompleted
                    ? "border-emerald-500/25 bg-[#141414] text-[#F5F5F5]"
                    : isActive
                      ? "border-[#525252] bg-[#1A1A1A] text-[#F5F5F5]"
                      : "border-[#242424] bg-[#111111] text-[#737373]"
              }`}
            >
              <div className="flex items-center justify-between gap-2 font-medium">
                <span className="flex items-center gap-1.5">
                  {isFailed ? (
                    <XCircle className="h-3.5 w-3.5 text-rose-400" />
                  ) : isCompleted ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                  ) : isSkippedReport ? (
                    <SkipForward className="h-3.5 w-3.5 text-[#737373]" />
                  ) : isActive ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-[#C9A66B]" />
                  ) : (
                    <Clock className="h-3.5 w-3.5 text-[#737373]" />
                  )}
                  {stage.label}
                </span>
                <span className="font-mono text-[11px]">{stage.targetPercent}%</span>
              </div>
              {summaryText && (
                <div className="mt-1 pl-5 text-[11px] text-[#A3A3A3]">{summaryText}</div>
              )}
              {isSkippedReport && !summaryText && (
                <div className="mt-1 pl-5 text-[11px] text-[#737373]">
                  Skipped (report disabled)
                </div>
              )}
            </li>
          );
        })}
      </ol>

      {pipeline.legal_disclaimer && (
        <div className="rounded-xl border border-[#242424] bg-[#111111] px-3 py-2 text-[11px] text-[#A3A3A3]">
          <strong className="font-semibold text-[#D4D4D4]">Notice: </strong>
          {pipeline.legal_disclaimer}
        </div>
      )}
    </div>
  );
}
