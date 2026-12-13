import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Eye,
  FolderOpen,
  Loader2,
  Plus,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Sparkles,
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
import { ResearchHero } from "../components/ResearchHero";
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
    <div className="mx-auto max-w-6xl space-y-7 px-4 py-8 sm:px-6 lg:px-10">
      {/* Page Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            Research tools
          </p>
          <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[34px]">
            AI analyses
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Explore conceptual relationships in your research. Findings are prompts for review, not
            legal conclusions.
          </p>
        </div>

        <Link
          to="/inventions"
          className="inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-white hover:shadow-md active:translate-y-0 active:scale-[0.98]"
        >
          <Plus className="h-3.5 w-3.5" />
          New analysis
        </Link>
      </div>

      {/* Photographic Research Hero */}
      <ResearchHero
        eyebrow="A STARTING POINT, NOT A VERDICT"
        title="Let the evidence"
        italicTitle="show its shape."
        description="Compare the language and concepts in your invention notes with public documents you have saved."
        actionLabel="Explore prior art"
        actionTo="/search"
        imageSrc="/images/ipr/analyses-patent-research.webp"
        imageAlt="White mechanical engineering patent drawings inspected with a brass magnifying glass and black fountain pen"
      />

      {/* Section Heading & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#202020] pb-4">
        <div className="flex items-center gap-4">
          <h2 className="flex items-center gap-2 text-base font-semibold text-[#F5F5F5]">
            <Activity className="h-4 w-4 text-[#BBA47A]" />
            Analysis Runs &amp; History
          </h2>
          <div className="hidden items-center gap-1 sm:flex">
            {[
              { value: "", label: "All runs" },
              { value: "completed", label: "Completed" },
              { value: "processing", label: "Active" },
              { value: "failed", label: "Failed" },
            ].map((tab) => (
              <button
                key={tab.label}
                type="button"
                onClick={() => {
                  setStatusFilter(tab.value);
                  setPageIndex(0);
                }}
                className={`border-b-2 px-2.5 py-1 text-xs font-medium transition ${
                  statusFilter === tab.value
                    ? "border-[#BBA47A] text-[#F5F5F5]"
                    : "border-transparent text-[#858585] hover:text-[#E5E5E5]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="analysis-status-filter" className="text-xs font-medium text-[#858585]">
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
            className="ipr-input rounded-lg px-3 py-1.5 text-xs"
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
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#242424] bg-[#121212] px-3 py-1.5 text-xs font-medium text-[#E5E5E5] transition hover:border-[#404040] hover:bg-[#171717] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${historyQuery.isFetching ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"
        >
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {selectedAnalysisId && (
        <section
          aria-label="Selected pipeline progress"
          className="rounded-[14px] border border-[#292929] bg-[#121212] p-5 shadow-studio"
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-[#F5F5F5]">
              Pipeline Run Details ({selectedAnalysisId.slice(0, 8)}…)
            </h3>
            <button
              type="button"
              onClick={() => {
                setSelectedAnalysisId(null);
                setRetryBanner(null);
              }}
              aria-label="Close pipeline details"
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1 text-xs font-medium text-[#A3A3A3] hover:bg-[#202020] hover:text-[#F5F5F5]"
            >
              <X className="h-3.5 w-3.5" />
              Close
            </button>
          </div>

          {detailStatusQuery.isLoading && !detailStatusQuery.data && (
            <div className="flex items-center gap-2 py-4 text-sm text-[#A3A3A3]">
              <Loader2 className="h-4 w-4 animate-spin text-[#F5F5F5]" />
              Loading pipeline stage telemetry...
            </div>
          )}

          {detailStatusQuery.isError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"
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
        <div className="flex items-center justify-center gap-2 py-16 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Loading analysis history...
        </div>
      ) : historyQuery.isError ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          <ShieldAlert className="h-5 w-5 shrink-0" />
          <span>
            {extractApiErrorMessage(historyQuery.error, "Failed to load analysis history.")}
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] p-10 text-center">
          <FolderOpen className="mx-auto h-9 w-9 text-[#525252]" />
          <h3 className="mt-3 text-base font-semibold text-[#F5F5F5]">No analysis runs found</h3>
          <p className="mt-1 text-sm text-[#858585]">
            Open an invention record to launch a unified analysis pipeline or run individual stages.
          </p>
          <Link
            to="/inventions"
            className="mt-4 inline-flex items-center rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] transition hover:bg-white"
          >
            Go to My Inventions
          </Link>
        </div>
      ) : (
        <div className="divide-y divide-[#202020] rounded-[14px] border border-[#242424] bg-[#121212]">
          {items.map((item) => {
            const isSelected = selectedAnalysisId === item.analysis_id;
            const canRetry = item.status === "failed" && item.execution_mode === "pipeline";
            return (
              <article
                key={item.analysis_id}
                className={`ipr-row-interactive group p-5 first:rounded-t-[14px] last:rounded-b-[14px] ${
                  isSelected ? "bg-[#191919]" : ""
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div className="flex min-w-0 items-start gap-3.5">
                    <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#292929] bg-[#0D0D0D]">
                      <Sparkles className="h-4 w-4 text-[#BBA47A]" />
                    </span>

                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          to={`/inventions/${item.invention_id}`}
                          className="text-sm font-semibold text-[#F5F5F5] hover:underline"
                        >
                          {item.invention_title}
                        </Link>
                        <span className="rounded border border-[#292929] bg-[#0D0D0D] px-2 py-0.5 text-[10.5px] font-medium text-[#A3A3A3]">
                          {item.execution_mode === "pipeline" ? "Unified Pipeline" : "Single Stage"}
                        </span>
                        <PipelineStatusBadge status={item.status} />
                      </div>

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#858585]">
                        <span>Stage: {formatPipelineStageLabel(item.current_stage)}</span>
                        <span>Progress: {item.progress_percent}%</span>
                        <span>Updated {new Date(item.updated_at).toLocaleDateString()}</span>
                        {item.warnings.length > 0 && (
                          <span className="inline-flex items-center gap-1 text-amber-300">
                            <AlertTriangle className="h-3.5 w-3.5" />
                            {item.warnings.length} warning(s)
                          </span>
                        )}
                      </div>

                      {item.error_message && (
                        <p className="text-xs text-rose-300">{item.error_message}</p>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setRetryBanner(null);
                        setActionError(null);
                        setSelectedAnalysisId(item.analysis_id);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] transition hover:bg-[#202020]"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      {isSelected ? "Inspecting" : "View Progress"}
                    </button>

                    {canRetry && (
                      <button
                        type="button"
                        onClick={() => retryMutation.mutate(item.analysis_id)}
                        disabled={retryMutation.isPending}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/25 disabled:opacity-60"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Retry
                      </button>
                    )}

                    <Link
                      to={`/inventions/${item.invention_id}`}
                      className="inline-flex items-center gap-1 rounded-lg bg-[#F5F5F5] px-3 py-1.5 text-xs font-semibold text-[#111111] transition-all duration-150 hover:bg-white active:scale-[0.97]"
                    >
                      Open Invention
                      <ArrowUpRight className="h-3.5 w-3.5 transition-transform duration-150 group-hover:translate-x-0.5" />
                    </Link>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {total > PAGE_SIZE && (
        <div className="flex items-center justify-between border-t border-[#202020] pt-4 text-xs text-[#A3A3A3]">
          <span>
            Page {pageIndex + 1} of {totalPages} ({total} total runs)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
              disabled={pageIndex === 0}
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Previous
            </button>
            <button
              type="button"
              onClick={() => setPageIndex((p) => p + 1)}
              disabled={offset + PAGE_SIZE >= total}
              className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
