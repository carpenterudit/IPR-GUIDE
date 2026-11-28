import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Eye,
  FolderOpen,
  Loader2,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  X,
} from "lucide-react";
import {
  getAnalysisPipelineStatus,
  listAnalysisHistory,
  retryAnalysisPipeline,
} from "../api/analysisApi";
import { extractApiErrorMessage } from "../api/client";
import {
  formatPipelineStageLabel,
  isTerminalPipelineStatus,
  PipelineStageTimeline,
  PipelineStatusBadge,
} from "../components/PipelineStageTimeline";
import { PipelineHistoryItem } from "../types/api";

const PAGE_SIZE = 10;

export function AnalysesPage({ pollIntervalMs = 1500 }: { pollIntervalMs?: number }) {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [pageIndex, setPageIndex] = useState(0);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState<string | null>(null);
  const [retryBanner, setRetryBanner] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const offset = pageIndex * PAGE_SIZE;

  const historyQuery = useQuery({
    queryKey: ["analysis-history", statusFilter, offset],
    queryFn: () =>
      listAnalysisHistory({
        status: statusFilter || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
  });

  const detailStatusQuery = useQuery({
    queryKey: ["pipeline-status", selectedAnalysisId],
    queryFn: () => getAnalysisPipelineStatus(selectedAnalysisId!),
    enabled: Boolean(selectedAnalysisId),
    retry: false,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (data && isTerminalPipelineStatus(data.status)) {
        return false;
      }
      if (query.state.error) {
        return false;
      }
      return pollIntervalMs;
    },
  });

  const retryMutation = useMutation({
    mutationFn: (analysisId: string) => retryAnalysisPipeline(analysisId),
    onSuccess: (resp) => {
      setActionError(null);
      setSelectedAnalysisId(resp.analysis_id);
      setRetryBanner(
        `Pipeline ${resp.retry_mode} from ${formatPipelineStageLabel(resp.resumed_from_stage)} (${resp.reused_stages.length} stage(s) reused).`
      );
      void queryClient.invalidateQueries({ queryKey: ["pipeline-status", resp.analysis_id] });
      void queryClient.invalidateQueries({ queryKey: ["analysis-history"] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Unable to retry pipeline execution."));
    },
  });

  const data = historyQuery.data;
  const items: PipelineHistoryItem[] = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold tracking-tight text-[#171526]">
            <Activity className="h-6 w-6 text-[#7775E8]" />
            Analysis Runs &amp; History
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Monitor active unified pipelines, inspect completed stages, and retry failed runs across
            your inventions.
          </p>
        </div>

        <div className="ipr-glass flex items-center gap-2 rounded-2xl px-3 py-2">
          <label htmlFor="analysis-status-filter" className="text-xs font-semibold text-[#27264D]">
            Status:
          </label>
          <select
            id="analysis-status-filter"
            aria-label="Filter by pipeline status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPageIndex(0);
            }}
            className="ipr-input rounded-xl px-3 py-1.5 text-sm"
          >
            <option value="">All statuses</option>
            <option value="queued">Queued</option>
            <option value="processing">Processing</option>
            <option value="completed">Completed</option>
            <option value="completed_with_warnings">Completed with Warnings</option>
            <option value="failed">Failed</option>
          </select>

          <button
            type="button"
            onClick={() => void historyQuery.refetch()}
            disabled={historyQuery.isFetching}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${historyQuery.isFetching ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700"
        >
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {selectedAnalysisId && (
        <section
          aria-label="Selected pipeline progress"
          className="rounded-xl border border-indigo-200 bg-white p-5 shadow-sm"
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              Pipeline Run Details ({selectedAnalysisId.slice(0, 8)}…)
            </h2>
            <button
              type="button"
              onClick={() => {
                setSelectedAnalysisId(null);
                setRetryBanner(null);
              }}
              aria-label="Close pipeline details"
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
            >
              <X className="h-3.5 w-3.5" />
              Close
            </button>
          </div>

          {detailStatusQuery.isLoading && !detailStatusQuery.data && (
            <div className="flex items-center gap-2 py-4 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Loading pipeline stage telemetry...
            </div>
          )}

          {detailStatusQuery.isError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700"
            >
              <ShieldAlert className="h-4 w-4 shrink-0" />
              <span>
                {extractApiErrorMessage(
                  detailStatusQuery.error,
                  "Unable to load selected pipeline status."
                )}
              </span>
            </div>
          )}

          {detailStatusQuery.data && (
            <PipelineStageTimeline
              pipeline={detailStatusQuery.data}
              retryInfoBanner={retryBanner}
              isRetrying={retryMutation.isPending}
              isRefreshing={detailStatusQuery.isFetching}
              onRefreshStatus={() => void detailStatusQuery.refetch()}
              onRetry={() => retryMutation.mutate(detailStatusQuery.data.analysis_id)}
            />
          )}
        </section>
      )}

      {historyQuery.isLoading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading analysis history...
        </div>
      ) : historyQuery.isError ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"
        >
          <ShieldAlert className="h-5 w-5 shrink-0" />
          <span>
            {extractApiErrorMessage(historyQuery.error, "Failed to load analysis history.")}
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <FolderOpen className="mx-auto h-10 w-10 text-slate-300" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">No analysis runs found</h2>
          <p className="mt-1 text-sm text-slate-500">
            Open an invention record to launch a unified analysis pipeline or run individual stages.
          </p>
          <Link
            to="/inventions"
            className="mt-4 inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Go to My Inventions
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const isSelected = selectedAnalysisId === item.analysis_id;
            const canRetry = item.status === "failed" && item.execution_mode === "pipeline";
            return (
              <article
                key={item.analysis_id}
                className={`ipr-glass-card rounded-2xl p-4 transition ${
                  isSelected ? "border-[#7775E8] ring-2 ring-[#7775E8]/20" : "hover:border-[#7775E8]/40"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={`/inventions/${item.invention_id}`}
                        className="text-base font-semibold text-indigo-700 hover:underline"
                      >
                        {item.invention_title}
                      </Link>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                        {item.execution_mode === "pipeline" ? "Unified Pipeline" : "Single Stage"}
                      </span>
                      <PipelineStatusBadge status={item.status} />
                    </div>

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                      <span>Stage: {formatPipelineStageLabel(item.current_stage)}</span>
                      <span>Progress: {item.progress_percent}%</span>
                      <span>Updated: {new Date(item.updated_at).toLocaleString()}</span>
                      {item.warnings.length > 0 && (
                        <span className="inline-flex items-center gap-1 text-amber-700">
                          <AlertTriangle className="h-3.5 w-3.5" />
                          {item.warnings.length} warning(s)
                        </span>
                      )}
                    </div>

                    {item.error_message && (
                      <p className="text-xs text-rose-700">{item.error_message}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setRetryBanner(null);
                        setActionError(null);
                        setSelectedAnalysisId(item.analysis_id);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      {isSelected ? "Inspecting" : "View Progress"}
                    </button>

                    {canRetry && (
                      <button
                        type="button"
                        onClick={() => retryMutation.mutate(item.analysis_id)}
                        disabled={retryMutation.isPending}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Retry
                      </button>
                    )}

                    <Link
                      to={`/inventions/${item.invention_id}`}
                      className="inline-flex items-center rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                    >
                      Open Invention
                    </Link>
                  </div>
                </div>
              </article>
            );
          })}

          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between border-t border-slate-200 pt-4 text-xs text-slate-600">
              <span>
                Page {pageIndex + 1} of {totalPages} ({total} total runs)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
                  disabled={pageIndex === 0}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 font-medium hover:bg-slate-50 disabled:opacity-50"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Previous
                </button>
                <button
                  type="button"
                  onClick={() => setPageIndex((p) => p + 1)}
                  disabled={offset + PAGE_SIZE >= total}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 font-medium hover:bg-slate-50 disabled:opacity-50"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
