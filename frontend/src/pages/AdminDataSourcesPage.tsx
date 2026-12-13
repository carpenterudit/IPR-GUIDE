import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Database,
  Info,
  KeyRound,
  Loader2,
  Pencil,
  Power,
  RefreshCw,
  ShieldAlert,
  X,
} from "lucide-react";
import {
  checkAdminDataSourceHealth,
  listAdminDataSources,
  updateAdminDataSource,
} from "../api/adminApi";
import { extractApiErrorMessage } from "../api/client";
import { AdminSubNav } from "../components/AdminSubNav";
import { AdminDataSource } from "../types/api";

function HealthBadge({ status }: { status?: string | null }) {
  if (!status) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#A3A3A3]">
        Not Checked
      </span>
    );
  }
  const normalized = status.toLowerCase();
  if (normalized === "healthy") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Healthy
      </span>
    );
  }
  if (normalized === "degraded") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-semibold text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5" />
        Degraded
      </span>
    );
  }
  if (normalized === "disabled") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#292929] bg-[#171717] px-2.5 py-0.5 text-xs font-semibold text-[#D4D4D4]">
        Disabled
      </span>
    );
  }
  if (normalized === "not_configured") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-semibold text-amber-200">
        Key Missing
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-xs font-semibold text-rose-300">
      <ShieldAlert className="h-3.5 w-3.5" />
      Unavailable
    </span>
  );
}

export function AdminDataSourcesPage() {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );
  const [checkingSourceId, setCheckingSourceId] = useState<string | null>(null);

  // Edit dialog state
  const [editingSource, setEditingSource] = useState<AdminDataSource | null>(null);
  const [editDisplayName, setEditDisplayName] = useState("");
  const [editEnabled, setEditEnabled] = useState(true);
  const [editMaxResults, setEditMaxResults] = useState(8);
  const [editTimeoutSeconds, setEditTimeoutSeconds] = useState(12);
  const [editValidationError, setEditValidationError] = useState<string | null>(null);

  // Confirm toggle dialog state
  const [toggleTarget, setToggleTarget] = useState<AdminDataSource | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ["admin-data-sources"],
    queryFn: listAdminDataSources,
  });

  const updateMutation = useMutation({
    mutationFn: ({
      sourceId,
      payload,
    }: {
      sourceId: string;
      payload: {
        display_name?: string;
        is_enabled?: boolean;
        max_results?: number;
        timeout_seconds?: number;
      };
    }) => updateAdminDataSource(sourceId, payload),
    onSuccess: (updated) => {
      setFeedback({
        type: "success",
        text: `Saved settings for ${updated.display_name} (${updated.provider_key}).`,
      });
      setEditingSource(null);
      setToggleTarget(null);
      setEditValidationError(null);
      void queryClient.invalidateQueries({ queryKey: ["admin-data-sources"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
    },
    onError: (err) => {
      const msg = extractApiErrorMessage(err, "Unable to update data-source configuration.");
      if (editingSource) {
        setEditValidationError(msg);
      } else {
        setFeedback({ type: "error", text: msg });
        setToggleTarget(null);
      }
    },
  });

  const healthMutation = useMutation({
    mutationFn: (sourceId: string) => {
      setCheckingSourceId(sourceId);
      return checkAdminDataSourceHealth(sourceId);
    },
    onSuccess: (res) => {
      setFeedback({
        type: res.status === "healthy" ? "success" : "error",
        text: `${res.data_source.display_name} check (${res.duration_ms} ms): ${res.summary}`,
      });
      void queryClient.invalidateQueries({ queryKey: ["admin-data-sources"] });
      void queryClient.invalidateQueries({ queryKey: ["admin-activity"] });
    },
    onError: (err) => {
      setFeedback({
        type: "error",
        text: extractApiErrorMessage(err, "Provider connectivity check failed."),
      });
    },
    onSettled: () => setCheckingSourceId(null),
  });

  const openEditDialog = (src: AdminDataSource) => {
    setEditingSource(src);
    setEditDisplayName(src.display_name);
    setEditEnabled(src.is_enabled);
    setEditMaxResults(src.max_results);
    setEditTimeoutSeconds(src.timeout_seconds);
    setEditValidationError(null);
  };

  const handleSaveEdit = (e: FormEvent) => {
    e.preventDefault();
    if (!editingSource) return;

    const cleanName = editDisplayName.trim();
    if (cleanName.length < 2) {
      setEditValidationError("Display name must be at least 2 characters.");
      return;
    }
    if (!Number.isInteger(editMaxResults) || editMaxResults < 1 || editMaxResults > 25) {
      setEditValidationError("Maximum results per query must be an integer between 1 and 25.");
      return;
    }
    if (
      !Number.isInteger(editTimeoutSeconds) ||
      editTimeoutSeconds < 2 ||
      editTimeoutSeconds > 60
    ) {
      setEditValidationError("Timeout must be an integer between 2 and 60 seconds.");
      return;
    }

    updateMutation.mutate({
      sourceId: editingSource.source_config_id,
      payload: {
        display_name: cleanName,
        is_enabled: editEnabled,
        max_results: editMaxResults,
        timeout_seconds: editTimeoutSeconds,
      },
    });
  };

  const items = sourcesQuery.data?.items ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-[#F5F5F5]">
            <Database className="h-6 w-6 text-[#C9A66B]" />
            Data-Source Governance
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Manage configured patent &amp; research providers, timeouts, result caps, and safe
            connectivity checks.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void sourcesQuery.refetch()}
          disabled={sourcesQuery.isFetching}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-sm font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${sourcesQuery.isFetching ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <AdminSubNav />

      <div className="flex items-start gap-2.5 rounded-2xl border border-[#292929] bg-[#111111] px-4 py-3 text-xs text-[#A3A3A3]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
        <span>
          Provider keys and endpoint URLs are strictly allowlisted and immutable to prevent SSRF or
          arbitrary URL injection. API credentials (e.g.{" "}
          <code className="rounded border border-[#292929] bg-[#191919] px-1.5 py-0.5 font-mono text-[#F5F5F5]">PATENTSVIEW_API_KEY</code>) are
          managed solely via backend environment variables and are never exposed in responses.
        </span>
      </div>

      {feedback && (
        <div
          role={feedback.type === "error" ? "alert" : "status"}
          className={`flex items-center justify-between gap-3 rounded-lg border px-4 py-3 text-sm ${
            feedback.type === "success"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
              : "border-rose-500/30 bg-rose-500/10 text-rose-200"
          }`}
        >
          <span>{feedback.text}</span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="text-xs font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {sourcesQuery.isLoading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Loading configured research providers...
        </div>
      ) : sourcesQuery.isError ? (
        <div
          role="alert"
          className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-5 text-sm text-rose-200"
        >
          {extractApiErrorMessage(sourcesQuery.error, "Unable to load configured data sources.")}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-[#292929] bg-[#111111] p-8 text-center text-sm text-[#A3A3A3]">
          No research data sources are registered yet.
        </div>
      ) : (
        <div className="grid gap-4">
          {items.map((src) => {
            const isChecking = checkingSourceId === src.source_config_id && healthMutation.isPending;
            return (
              <div
                key={src.source_config_id}
                className="rounded-2xl border border-[#292929] bg-[#111111] p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-semibold text-[#F5F5F5]">{src.display_name}</h2>
                      <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 font-mono text-xs text-[#A3A3A3]">
                        {src.provider_key}
                      </span>
                      <span className="rounded border border-[#333333] bg-[#191919] px-2 py-0.5 text-xs font-medium capitalize text-[#C9A66B]">
                        {src.source_type.replace(/_/g, " ")}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          src.is_enabled
                            ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                            : "border border-[#292929] bg-[#171717] text-[#737373]"
                        }`}
                      >
                        {src.is_enabled ? "Enabled" : "Disabled"}
                      </span>
                      <HealthBadge status={src.last_health_status} />
                    </div>

                    <div className="text-xs text-[#737373]">
                      Endpoint:{" "}
                      <span className="font-mono text-[#D4D4D4]">{src.endpoint_display}</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => healthMutation.mutate(src.source_config_id)}
                      disabled={isChecking || updateMutation.isPending}
                      className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold disabled:opacity-50"
                    >
                      {isChecking ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Activity className="h-3.5 w-3.5" />
                      )}
                      Test Connection
                    </button>

                    <button
                      type="button"
                      onClick={() => openEditDialog(src)}
                      disabled={updateMutation.isPending}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-semibold text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                      Edit Config
                    </button>

                    <button
                      type="button"
                      onClick={() => setToggleTarget(src)}
                      disabled={updateMutation.isPending}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold disabled:opacity-50 ${
                        src.is_enabled
                          ? "border border-rose-500/30 bg-rose-500/10 text-rose-200 hover:bg-rose-500/20"
                          : "border border-emerald-500/30 bg-emerald-500/10 text-emerald-200 hover:bg-emerald-500/20"
                      }`}
                    >
                      <Power className="h-3.5 w-3.5" />
                      {src.is_enabled ? "Disable" : "Enable"}
                    </button>
                  </div>
                </div>

                <div className="mt-4 grid gap-3 border-t border-[#242424] pt-3 text-xs text-[#A3A3A3] sm:grid-cols-4">
                  <div className="flex items-center gap-1.5">
                    <KeyRound className="h-3.5 w-3.5 text-[#737373]" />
                    <span>
                      API Key:{" "}
                      {src.requires_api_key ? (
                        src.api_key_configured ? (
                          <strong className="text-emerald-300">
                            Required ({src.api_key_env_var} set)
                          </strong>
                        ) : (
                          <strong className="text-amber-300">
                            Required ({src.api_key_env_var} missing)
                          </strong>
                        )
                      ) : (
                        <span className="text-[#D4D4D4]">Not required</span>
                      )}
                    </span>
                  </div>

                  <div>
                    Max Results Cap: <strong className="text-[#F5F5F5]">{src.max_results}</strong>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-[#737373]" />
                    <span>
                      Timeout: <strong className="text-[#F5F5F5]">{src.timeout_seconds}s</strong>
                    </span>
                  </div>

                  <div>
                    Last Checked:{" "}
                    <span className="text-[#D4D4D4]">
                      {src.last_health_checked_at
                        ? new Date(src.last_health_checked_at).toLocaleString()
                        : "Never"}
                    </span>
                  </div>
                </div>

                {src.last_health_error && (
                  <div className="mt-3 rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                    <strong>Last Check Detail:</strong> {src.last_health_error}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Confirm Enable / Disable Modal */}
      {toggleTarget && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-toggle-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-md rounded-2xl border border-[#292929] bg-[#111111] p-6 shadow-2xl">
            <h3 id="confirm-toggle-title" className="text-lg font-semibold text-[#F5F5F5]">
              {toggleTarget.is_enabled ? "Disable" : "Enable"} {toggleTarget.display_name}?
            </h3>
            <p className="mt-2 text-sm text-[#A3A3A3]">
              {toggleTarget.is_enabled
                ? `Disabling '${toggleTarget.provider_key}' will immediately skip it across prior-art discovery and standalone search runs.`
                : `Enabling '${toggleTarget.provider_key}' allows runtime search and discovery jobs to query it (provided required environment credentials are set).`}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setToggleTarget(null)}
                className="rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-sm font-medium text-[#D4D4D4] hover:bg-[#202020]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={updateMutation.isPending}
                onClick={() =>
                  updateMutation.mutate({
                    sourceId: toggleTarget.source_config_id,
                    payload: { is_enabled: !toggleTarget.is_enabled },
                  })
                }
                className={`rounded-xl px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 ${
                  toggleTarget.is_enabled
                    ? "bg-rose-600 hover:bg-rose-700"
                    : "bg-emerald-600 hover:bg-emerald-700"
                }`}
              >
                {updateMutation.isPending
                  ? "Applying..."
                  : toggleTarget.is_enabled
                    ? "Confirm Disable"
                    : "Confirm Enable"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Configuration Modal */}
      {editingSource && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="edit-source-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
        >
          <div className="w-full max-w-lg rounded-2xl border border-[#292929] bg-[#111111] p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#242424] pb-3">
              <h3 id="edit-source-title" className="text-lg font-semibold text-[#F5F5F5]">
                Configure {editingSource.display_name}
              </h3>
              <button
                type="button"
                aria-label="Close configuration dialog"
                onClick={() => setEditingSource(null)}
                className="rounded-lg p-1 text-[#737373] hover:bg-[#202020] hover:text-[#F5F5F5]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveEdit} className="mt-4 space-y-4">
              {editValidationError && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200"
                >
                  {editValidationError}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-[#737373]">
                  Provider Key (Immutable)
                </label>
                <input
                  type="text"
                  value={editingSource.provider_key}
                  disabled
                  className="mt-1 w-full rounded-xl border border-[#242424] bg-[#0D0D0D] px-3 py-2 font-mono text-sm text-[#737373]"
                />
              </div>

              <div>
                <label
                  htmlFor="ds-display-name"
                  className="block text-sm font-medium text-[#D4D4D4]"
                >
                  Display Name
                </label>
                <input
                  id="ds-display-name"
                  type="text"
                  value={editDisplayName}
                  onChange={(e) => setEditDisplayName(e.target.value)}
                  maxLength={100}
                  required
                  className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="ds-max-results"
                    className="block text-sm font-medium text-[#D4D4D4]"
                  >
                    Max Results (1–25)
                  </label>
                  <input
                    id="ds-max-results"
                    type="number"
                    min={1}
                    max={25}
                    value={editMaxResults}
                    onChange={(e) => setEditMaxResults(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                  />
                </div>
                <div>
                  <label
                    htmlFor="ds-timeout"
                    className="block text-sm font-medium text-[#D4D4D4]"
                  >
                    Timeout Seconds (2–60)
                  </label>
                  <input
                    id="ds-timeout"
                    type="number"
                    min={2}
                    max={60}
                    value={editTimeoutSeconds}
                    onChange={(e) => setEditTimeoutSeconds(Number(e.target.value))}
                    className="mt-1 w-full rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 rounded-xl border border-[#242424] bg-[#0D0D0D] px-3 py-2.5 text-sm text-[#F5F5F5]">
                <input
                  type="checkbox"
                  checked={editEnabled}
                  onChange={(e) => setEditEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
                />
                Enable this provider for discovery and standalone search
              </label>

              <div className="flex justify-end gap-2 border-t border-[#242424] pt-4">
                <button
                  type="button"
                  onClick={() => setEditingSource(null)}
                  className="rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-sm font-medium text-[#D4D4D4] hover:bg-[#202020]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={updateMutation.isPending}
                  className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
                >
                  {updateMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                  Save Configuration
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
