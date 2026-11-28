import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Eye,
  Info,
  Loader2,
  RefreshCw,
  ScrollText,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import { getAdminSystemLogDetail, listAdminSystemLogs } from "../api/adminApi";
import { extractApiErrorMessage } from "../api/client";
import { AdminSubNav } from "../components/AdminSubNav";
import { SystemLogLevel } from "../types/api";

const PAGE_LIMIT = 20;

function SeverityBadge({ level }: { level: string }) {
  const upper = level.toUpperCase();
  if (upper === "ERROR") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
        <AlertCircle className="h-3 w-3" />
        ERROR
      </span>
    );
  }
  if (upper === "WARNING") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
        <AlertTriangle className="h-3 w-3" />
        WARNING
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-800">
      <Info className="h-3 w-3" />
      INFO
    </span>
  );
}

export function AdminSystemLogsPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [levelFilter, setLevelFilter] = useState<"" | SystemLogLevel>("");
  const [moduleFilter, setModuleFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [offset, setOffset] = useState(0);
  const [selectedLogId, setSelectedLogId] = useState<string | null>(null);

  const logsQuery = useQuery({
    queryKey: [
      "admin-system-logs",
      searchQuery,
      levelFilter,
      moduleFilter,
      startDate,
      endDate,
      offset,
    ],
    queryFn: () =>
      listAdminSystemLogs({
        q: searchQuery.trim() || undefined,
        level: levelFilter || undefined,
        module: moduleFilter || undefined,
        start_date: startDate ? `${startDate}T00:00:00Z` : undefined,
        end_date: endDate ? `${endDate}T23:59:59Z` : undefined,
        limit: PAGE_LIMIT,
        offset,
      }),
  });

  const detailQuery = useQuery({
    queryKey: ["admin-system-log-detail", selectedLogId],
    queryFn: () => getAdminSystemLogDetail(selectedLogId!),
    enabled: Boolean(selectedLogId),
  });

  const resetFilters = () => {
    setSearchQuery("");
    setLevelFilter("");
    setModuleFilter("");
    setStartDate("");
    setEndDate("");
    setOffset(0);
  };

  const items = logsQuery.data?.items ?? [];
  const total = logsQuery.data?.total ?? 0;
  const availableModules = logsQuery.data?.available_modules ?? [];

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900">
            <ScrollText className="h-6 w-6 text-indigo-600" />
            Operational System Logs
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Inspect persisted application &amp; pipeline operational events separately from admin
            audit actions. Secrets and local server paths are automatically scrubbed.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void logsQuery.refetch()}
          disabled={logsQuery.isFetching}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${logsQuery.isFetching ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <AdminSubNav />

      {/* Filter Bar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              aria-label="Search system logs"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setOffset(0);
              }}
              placeholder="Search message or module..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <select
            aria-label="Filter by severity"
            value={levelFilter}
            onChange={(e) => {
              setLevelFilter(e.target.value as "" | SystemLogLevel);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Severities</option>
            <option value="INFO">INFO</option>
            <option value="WARNING">WARNING</option>
            <option value="ERROR">ERROR</option>
          </select>

          <select
            aria-label="Filter by module"
            value={moduleFilter}
            onChange={(e) => {
              setModuleFilter(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Modules</option>
            {availableModules.map((mod) => (
              <option key={mod} value={mod}>
                {mod}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="Start date"
            value={startDate}
            onChange={(e) => {
              setStartDate(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />

          <input
            type="date"
            aria-label="End date"
            value={endDate}
            onChange={(e) => {
              setEndDate(e.target.value);
              setOffset(0);
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>

        {(searchQuery || levelFilter || moduleFilter || startDate || endDate) && (
          <div className="mt-3 flex justify-end">
            <button
              type="button"
              onClick={resetFilters}
              className="text-xs font-medium text-indigo-600 hover:underline"
            >
              Clear Filters
            </button>
          </div>
        )}
      </div>

      {/* Results Area */}
      {logsQuery.isLoading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading operational system logs...
        </div>
      ) : logsQuery.isError ? (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-800"
        >
          {extractApiErrorMessage(logsQuery.error, "Unable to load operational system logs.")}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
          <ShieldCheck className="mx-auto h-8 w-8 text-slate-300" />
          <p className="mt-2 text-sm font-medium text-slate-700">
            No operational log entries match the current filters.
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Logs are persisted to PostgreSQL as platform operations occur; historical console-only
            events are not backfilled.
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Module</th>
                  <th className="px-4 py-3">Message</th>
                  <th className="px-4 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((entry) => (
                  <tr key={entry.log_id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500">
                      {new Date(entry.created_at).toLocaleString()}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <SeverityBadge level={entry.level} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">
                        {entry.module}
                      </span>
                    </td>
                    <td className="max-w-md truncate px-4 py-3 text-slate-800" title={entry.message}>
                      {entry.message}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedLogId(entry.log_id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
            <span>
              Showing {offset + 1}–{Math.min(offset + PAGE_LIMIT, total)} of {total} entries
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_LIMIT))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" />
                Previous
              </button>
              <button
                type="button"
                disabled={offset + PAGE_LIMIT >= total}
                onClick={() => setOffset((prev) => prev + PAGE_LIMIT)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Detail Dialog */}
      {selectedLogId && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="log-detail-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 id="log-detail-title" className="text-lg font-semibold text-slate-900">
                Operational Log Details
              </h3>
              <button
                type="button"
                aria-label="Close log details"
                onClick={() => setSelectedLogId(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {detailQuery.isLoading ? (
              <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
                <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
                Loading sanitized log entry...
              </div>
            ) : detailQuery.isError ? (
              <div
                role="alert"
                className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
              >
                {extractApiErrorMessage(detailQuery.error, "Unable to fetch log details.")}
              </div>
            ) : detailQuery.data ? (
              <div className="mt-4 space-y-4 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge level={detailQuery.data.level} />
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">
                    {detailQuery.data.module}
                  </span>
                  <span className="text-xs text-slate-500">
                    {new Date(detailQuery.data.created_at).toLocaleString()}
                  </span>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Sanitized Message
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-slate-900">
                    {detailQuery.data.message}
                  </p>
                </div>

                <div className="grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
                  <div>
                    Log ID: <span className="font-mono text-slate-800">{detailQuery.data.log_id}</span>
                  </div>
                  <div>
                    User ID:{" "}
                    <span className="font-mono text-slate-800">
                      {detailQuery.data.user_id ?? "System"}
                    </span>
                  </div>
                </div>

                <div>
                  <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Sanitized Metadata JSON
                  </div>
                  {detailQuery.data.metadata_json ? (
                    <pre className="mt-1.5 max-h-64 overflow-auto rounded-lg border border-slate-200 bg-slate-900 p-3 text-xs text-slate-100">
                      {JSON.stringify(detailQuery.data.metadata_json, null, 2)}
                    </pre>
                  ) : (
                    <p className="mt-1 text-xs text-slate-500">
                      No structured metadata attached to this log entry.
                    </p>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
