import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  History,
  Loader2,
  Play,
  ShieldAlert,
} from "lucide-react";
import {
  getAnalysisPipelineStatus,
  listAnalysisHistory,
  retryAnalysisPipeline,
  startAnalysisPipeline,
} from "../api/analysisApi";
import { extractApiErrorMessage } from "../api/client";
import { ApiErrorEnvelope, PipelineStatusResponse } from "../types/api";
import {
  formatPipelineStageLabel,
  isTerminalPipelineStatus,
  PipelineStageTimeline,
} from "./PipelineStageTimeline";

interface UnifiedPipelineSectionProps {
  inventionId: string;
  pollIntervalMs?: number;
}

const DEFAULT_POLL_INTERVAL_MS = 1500;
const FATAL_POLL_HTTP_STATUSES = new Set([401, 403, 404]);

function isFatalPollError(error: unknown): boolean {
  if (axios.isAxiosError(error) && error.response?.status) {
    return FATAL_POLL_HTTP_STATUSES.has(error.response.status);
  }
  return false;
}

export function UnifiedPipelineSection({
  inventionId,
  pollIntervalMs = DEFAULT_POLL_INTERVAL_MS,
}: UnifiedPipelineSectionProps) {
  const queryClient = useQueryClient();
  const [selectedAnalysisId, setSelectedAnalysisId] = useState<string | null>(null);
  const [generateReport, setGenerateReport] = useState(true);
  const [includeAppendixUrls, setIncludeAppendixUrls] = useState(true);
  const [forceRerun, setForceRerun] = useState(false);
  const [executionNote, setExecutionNote] = useState<string | null>(null);
  const [retryBanner, setRetryBanner] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const invalidatedCompletedRef = useRef<Set<string>>(new Set());

  const historyQuery = useQuery({
    queryKey: ["invention-pipeline-history", inventionId],
    queryFn: () =>
      listAnalysisHistory({
        invention_id: inventionId,
        limit: 10,
        offset: 0,
      }),
    enabled: Boolean(inventionId),
  });

  const pipelineRuns = (historyQuery.data?.items ?? []).filter(
    (item) => item.execution_mode === "pipeline"
  );
  const activeAnalysisId = selectedAnalysisId ?? pipelineRuns[0]?.analysis_id ?? null;

  const statusQuery = useQuery({
    queryKey: ["pipeline-status", activeAnalysisId],
    queryFn: () => getAnalysisPipelineStatus(activeAnalysisId!),
    enabled: Boolean(activeAnalysisId),
    retry: false,
    refetchInterval: (query) => {
      const currentData = query.state.data;
      if (currentData && isTerminalPipelineStatus(currentData.status)) {
        return false;
      }
      if (query.state.error && isFatalPollError(query.state.error)) {
        return false;
      }
      return pollIntervalMs;
    },
  });

  const currentPipeline = statusQuery.data;

  useEffect(() => {
    if (!currentPipeline) return;
    if (
      (currentPipeline.status === "completed" ||
        currentPipeline.status === "completed_with_warnings") &&
      !invalidatedCompletedRef.current.has(currentPipeline.analysis_id)
    ) {
      invalidatedCompletedRef.current.add(currentPipeline.analysis_id);
      void queryClient.invalidateQueries({ queryKey: ["invention-analyses", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-search-runs", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-sources", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-comparisons", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-gaps", inventionId] });
      void queryClient.invalidateQueries({
        queryKey: ["invention-recommendations", inventionId],
      });
      void queryClient.invalidateQueries({ queryKey: ["invention-reports", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["my-reports"] });
      void queryClient.invalidateQueries({ queryKey: ["analysis-history"] });
      void queryClient.invalidateQueries({
        queryKey: ["invention-pipeline-history", inventionId],
      });
    }
  }, [currentPipeline, inventionId, queryClient]);

  const startMutation = useMutation({
    mutationFn: () =>
      startAnalysisPipeline({
        invention_id: inventionId,
        generate_report: generateReport,
        include_appendix_urls: generateReport ? includeAppendixUrls : false,
        force_rerun: forceRerun,
      }),
    onSuccess: (resp) => {
      setActionError(null);
      setRetryBanner(null);
      setExecutionNote(resp.execution_note);
      const seededStatus: PipelineStatusResponse = {
        analysis_id: resp.analysis_id,
        invention_id: resp.invention_id,
        execution_mode: resp.execution_mode,
        status: resp.status,
        current_stage: resp.current_stage,
        progress_percent: resp.progress_percent,
        generate_report: resp.generate_report,
        completed_stages: resp.completed_stages,
        stage_results: {},
        warnings: [],
        error_message: null,
        legal_disclaimer: resp.legal_disclaimer,
        started_at: resp.started_at,
        completed_at: null,
        created_at: resp.created_at,
        updated_at: resp.updated_at,
      };
      queryClient.setQueryData(["pipeline-status", resp.analysis_id], seededStatus);
      setSelectedAnalysisId(resp.analysis_id);
      void queryClient.invalidateQueries({
        queryKey: ["invention-pipeline-history", inventionId],
      });
      void queryClient.invalidateQueries({ queryKey: ["analysis-history"] });
    },
    onError: (err) => {
      if (axios.isAxiosError<ApiErrorEnvelope>(err) && err.response?.status === 409) {
        const activeId = err.response.data?.error?.details?.active_analysis_id;
        if (typeof activeId === "string" && activeId.length > 0) {
          setSelectedAnalysisId(activeId);
        }
      }
      setActionError(extractApiErrorMessage(err, "Failed to start unified analysis pipeline."));
    },
  });

  const retryMutation = useMutation({
    mutationFn: (analysisId: string) => retryAnalysisPipeline(analysisId),
    onSuccess: (resp) => {
      setActionError(null);
      invalidatedCompletedRef.current.delete(resp.analysis_id);
      setRetryBanner(
        `Pipeline ${resp.retry_mode} from ${formatPipelineStageLabel(resp.resumed_from_stage)} (${resp.reused_stages.length} stage(s) reused).`
      );
      queryClient.setQueryData<PipelineStatusResponse | undefined>(
        ["pipeline-status", resp.analysis_id],
        (prev) =>
          prev
            ? {
                ...prev,
                status: resp.status,
                current_stage: resp.current_stage,
                progress_percent: resp.progress_percent,
                completed_stages: resp.completed_stages,
                error_message: null,
                completed_at: null,
                updated_at: resp.updated_at,
              }
            : prev
      );
      void queryClient.invalidateQueries({ queryKey: ["pipeline-status", resp.analysis_id] });
      void queryClient.invalidateQueries({
        queryKey: ["invention-pipeline-history", inventionId],
      });
      void queryClient.invalidateQueries({ queryKey: ["analysis-history"] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Failed to retry pipeline execution."));
    },
  });

  const isPipelineRunning = Boolean(
    currentPipeline &&
      (currentPipeline.status === "queued" || currentPipeline.status === "processing")
  );

  const transientPollWarning =
    statusQuery.isError && currentPipeline && !isFatalPollError(statusQuery.error)
      ? `Temporary polling error (${extractApiErrorMessage(statusQuery.error, "Network error")}). Automatic status monitoring will retry.`
      : null;

  const fatalStatusError =
    statusQuery.isError && (!currentPipeline || isFatalPollError(statusQuery.error))
      ? extractApiErrorMessage(statusQuery.error, "Unable to retrieve pipeline status.")
      : null;

  return (
    <section
      aria-labelledby="unified-pipeline-heading"
      className="ipr-glass rounded-2xl p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2
            id="unified-pipeline-heading"
            className="flex items-center gap-2 text-lg font-semibold text-[#F5F5F5]"
          >
            <Activity className="h-5 w-5 text-[#C9A66B]" />
            Unified Analysis Pipeline (End-to-End)
          </h2>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Execute document validation, AI feature extraction, prior-art search, similarity &amp;
            gap comparison, and optional PDF report generation in one orchestrated run.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/analyses"
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-sm font-semibold text-[#F5F5F5] transition hover:bg-[#202020]"
          >
            <History className="h-4 w-4 text-[#C9A66B]" />
            Analysis History
          </Link>
          <button
            type="button"
            onClick={() => startMutation.mutate()}
            disabled={startMutation.isPending || isPipelineRunning}
            className="ipr-btn-gradient inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-60"
          >
            {startMutation.isPending || isPipelineRunning ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {startMutation.isPending
              ? "Queuing Pipeline..."
              : isPipelineRunning
                ? "Pipeline Running..."
                : "Run Full Analysis Pipeline"}
          </button>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-5 border-t border-[#242424] pt-3 text-xs text-[#D4D4D4]">
        <label className="inline-flex items-center gap-2">
          <input
            type="checkbox"
            checked={generateReport}
            onChange={(e) => setGenerateReport(e.target.checked)}
            className="h-4 w-4 rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          <span>Generate PDF report automatically</span>
        </label>

        <label className="inline-flex items-center gap-2">
          <input
            type="checkbox"
            checked={includeAppendixUrls}
            disabled={!generateReport}
            onChange={(e) => setIncludeAppendixUrls(e.target.checked)}
            className="h-4 w-4 rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5] disabled:opacity-50"
          />
          <span>Include source URL appendix in PDF</span>
        </label>

        <label className="inline-flex items-center gap-2">
          <input
            type="checkbox"
            checked={forceRerun}
            onChange={(e) => setForceRerun(e.target.checked)}
            className="h-4 w-4 rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          <span>Force re-run all stages</span>
        </label>
      </div>

      {pipelineRuns.length > 1 && (
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#A3A3A3]">
          <label htmlFor="invention-pipeline-run-select" className="font-medium">
            Pipeline Run:
          </label>
          <select
            id="invention-pipeline-run-select"
            value={activeAnalysisId ?? ""}
            onChange={(e) => {
              setRetryBanner(null);
              setActionError(null);
              setSelectedAnalysisId(e.target.value);
            }}
            className="rounded-lg border border-[#292929] bg-[#191919] px-2.5 py-1 text-xs text-[#F5F5F5]"
          >
            {pipelineRuns.map((run) => (
              <option key={run.analysis_id} value={run.analysis_id}>
                {new Date(run.created_at).toLocaleString()} — {run.status} ({run.progress_percent}%)
              </option>
            ))}
          </select>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"
        >
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {fatalStatusError && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-200"
        >
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{fatalStatusError}</span>
        </div>
      )}

      {statusQuery.isLoading && activeAnalysisId && !currentPipeline && (
        <div className="mt-4 flex items-center gap-2 text-sm text-[#A3A3A3]">
          <Loader2 className="h-4 w-4 animate-spin text-[#F5F5F5]" />
          Loading pipeline status...
        </div>
      )}

      {currentPipeline && (
        <div className="mt-4">
          <PipelineStageTimeline
            pipeline={currentPipeline}
            executionNote={executionNote}
            pollingWarning={transientPollWarning}
            retryInfoBanner={retryBanner}
            isRetrying={retryMutation.isPending}
            isRefreshing={statusQuery.isFetching}
            onRefreshStatus={() => void statusQuery.refetch()}
            onRetry={() => retryMutation.mutate(currentPipeline.analysis_id)}
          />
        </div>
      )}

      {!activeAnalysisId && !historyQuery.isLoading && (
        <p className="mt-4 rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-3 text-xs text-[#A3A3A3]">
          No unified pipeline run has been executed for this invention yet. Click{" "}
          <strong>Run Full Analysis Pipeline</strong> above to start all research stages
          automatically, or run individual modules below.
        </p>
      )}
    </section>
  );
}
