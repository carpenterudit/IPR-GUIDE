import { FormEvent, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Ban,
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  FileSearch,
  Info,
  Loader2,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { searchStandalonePriorArt } from "../api/discoveryApi";
import {
  ProviderKey,
  StandaloneProviderStatus,
  StandaloneSearchResultItem,
} from "../types/api";

const PROVIDER_CHOICES: { key: ProviderKey; label: string; hint?: string }[] = [
  { key: "openalex", label: "OpenAlex" },
  { key: "crossref", label: "Crossref" },
  { key: "arxiv", label: "arXiv" },
  { key: "demo_patent_corpus", label: "Demo Patent Corpus" },
  { key: "patentsview", label: "PatentsView (Optional Key)" },
];

const EXAMPLE_QUERIES = [
  "solar MPPT charge controller",
  "blockchain medical record access",
  "ultrasonic water leak sensor",
  "battery thermal management",
];

function isSafeHttpUrl(raw?: string | null): raw is string {
  if (!raw) return false;
  return /^https?:\/\/[^\s]+$/i.test(raw.trim());
}

function ProviderStatusChip({ item }: { item: StandaloneProviderStatus }) {
  const styles: Record<StandaloneProviderStatus["status"], string> = {
    success: "border-emerald-200 bg-emerald-50 text-emerald-800",
    empty: "border-slate-200 bg-slate-100 text-slate-700",
    failed: "border-rose-200 bg-rose-50 text-rose-800",
    rate_limited: "border-amber-200 bg-amber-50 text-amber-800",
    disabled: "border-slate-200 bg-slate-50 text-slate-500",
    timeout: "border-orange-200 bg-orange-50 text-orange-800",
  };

  const renderIcon = () => {
    switch (item.status) {
      case "success":
        return <CheckCircle2 className="h-3.5 w-3.5" />;
      case "empty":
        return <Info className="h-3.5 w-3.5" />;
      case "disabled":
        return <Ban className="h-3.5 w-3.5" />;
      case "timeout":
        return <Clock className="h-3.5 w-3.5" />;
      default:
        return <AlertTriangle className="h-3.5 w-3.5" />;
    }
  };

  return (
    <span
      title={item.error_detail ?? undefined}
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs ${styles[item.status]}`}
    >
      {renderIcon()}
      <span className="font-medium">{item.display_name}</span>
      <span>
        {item.status.replace(/_/g, " ")} ({item.results_count})
      </span>
    </span>
  );
}

function SearchResultCard({ item }: { item: StandaloneSearchResultItem }) {
  const bandClass =
    item.relevance_band === "High"
      ? "border-indigo-200 bg-indigo-50 text-indigo-800"
      : item.relevance_band === "Moderate"
      ? "border-sky-200 bg-sky-50 text-sky-800"
      : "border-slate-200 bg-slate-100 text-slate-700";

  const providerLabel =
    item.source === "openalex"
      ? "OpenAlex"
      : item.source === "crossref"
      ? "Crossref"
      : item.source === "arxiv"
      ? "arXiv"
      : item.source === "demo_patent_corpus"
      ? "Demo Patent Corpus"
      : item.source === "patentsview"
      ? "USPTO PatentsView"
      : item.source;

  return (
    <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-200">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
            #{item.rank_order}
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
              item.is_demo_data
                ? "border-amber-200 bg-amber-50 text-amber-800"
                : "border-sky-200 bg-sky-50 text-sky-800"
            }`}
          >
            <BookOpen className="h-3 w-3" />
            {providerLabel}
            {item.is_demo_data ? " (Demo Data)" : ""}
          </span>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium capitalize text-slate-700">
            {item.document_type.replace(/_/g, " ")}
          </span>
        </div>

        <div className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${bandClass}`}>
          Relevance Estimate: {item.relevance_percent}% ({item.relevance_band})
        </div>
      </div>

      <h2 className="mt-3 text-base font-semibold text-slate-900">{item.title}</h2>

      <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
        {item.authors.length > 0 && (
          <span>
            Authors: {item.authors.slice(0, 4).join(", ")}
            {item.authors.length > 4 ? " et al." : ""}
          </span>
        )}
        {item.publication_date && <span>Published: {item.publication_date}</span>}
        {item.doi && <span>DOI: {item.doi}</span>}
        {!item.doi && item.publication_number && <span>Ref: {item.publication_number}</span>}
      </div>

      {item.abstract ? (
        <p className="mt-3 text-sm leading-relaxed text-slate-700 line-clamp-4">
          {item.abstract}
        </p>
      ) : (
        <p className="mt-2.5 text-xs italic text-slate-400">
          Abstract not provided by upstream source.
        </p>
      )}

      <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs text-slate-700">
        <div className="font-medium text-slate-800">{item.score_explanation}</div>
        <div className="mt-0.5 text-[11px] text-slate-500">{item.score_label}</div>
        {item.matched_keywords.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {item.matched_keywords.map((kw) => (
              <span
                key={kw}
                className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700"
              >
                {kw}
              </span>
            ))}
          </div>
        )}
      </div>

      {item.metadata_limitations.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {item.metadata_limitations.map((lim) => (
            <span
              key={lim}
              className="rounded border border-amber-200 bg-amber-50/70 px-2 py-0.5 text-[11px] text-amber-800"
            >
              {lim}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
        <span>Retrieved {new Date(item.retrieved_at).toLocaleString()}</span>
        {isSafeHttpUrl(item.source_url) ? (
          <a
            href={item.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-800"
          >
            View Original Source
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : (
          <span className="italic text-slate-400">No valid external URL provided</span>
        )}
      </div>
    </article>
  );
}

export function PatentSearchPage() {
  const [inputQuery, setInputQuery] = useState("");
  const [selectedProviders, setSelectedProviders] = useState<ProviderKey[]>([
    "openalex",
    "crossref",
    "arxiv",
    "demo_patent_corpus",
  ]);
  const [limit, setLimit] = useState<number>(20);
  const [submittedParams, setSubmittedParams] = useState<{
    q: string;
    providers: ProviderKey[];
    limit: number;
    page: number;
  } | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);

  const searchQuery = useQuery({
    queryKey: [
      "standalone-patent-search",
      submittedParams?.q,
      submittedParams?.providers.join(","),
      submittedParams?.limit,
      submittedParams?.page,
    ],
    queryFn: () => searchStandalonePriorArt(submittedParams!),
    enabled: Boolean(submittedParams && submittedParams.q.length >= 2),
    retry: false,
  });

  const toggleProvider = (key: ProviderKey) => {
    setSelectedProviders((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key]
    );
  };

  const runSearch = (queryText: string, targetPage = 1) => {
    const trimmed = queryText.trim().replace(/\s+/g, " ");
    if (trimmed.length < 2) {
      setValidationError("Enter at least 2 characters to search prior-art sources.");
      return;
    }
    if (trimmed.length > 300) {
      setValidationError("Search query cannot exceed 300 characters.");
      return;
    }
    if (selectedProviders.length === 0) {
      setValidationError("Select at least one search provider.");
      return;
    }
    setValidationError(null);
    setSubmittedParams({
      q: trimmed,
      providers: [...selectedProviders],
      limit,
      page: targetPage,
    });
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    runSearch(inputQuery, 1);
  };

  const data = searchQuery.data;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-[#171526]">
            Standalone Patent &amp; Research Search
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Explore related patents and scholarly literature across OpenAlex, Crossref, arXiv, and
            the Demo Patent Corpus without creating an invention first.
          </p>
        </div>
      </div>

      <section className="ipr-glass rounded-2xl p-6">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#7775E8]" />
              <label htmlFor="patent-search-input" className="sr-only">
                Search technical keywords
              </label>
              <input
                id="patent-search-input"
                type="search"
                maxLength={300}
                value={inputQuery}
                onChange={(e) => setInputQuery(e.target.value)}
                placeholder="Search technical keywords, mechanisms, or domain concepts (e.g., adaptive solar MPPT)..."
                className="ipr-input w-full rounded-xl py-2.5 pl-9 pr-9 text-sm"
              />
              {inputQuery && (
                <button
                  type="button"
                  aria-label="Clear search query"
                  onClick={() => {
                    setInputQuery("");
                    setValidationError(null);
                  }}
                  className="absolute right-2.5 top-2.5 rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-2">
              <label htmlFor="search-limit" className="text-xs font-medium text-slate-600">
                Per page
              </label>
              <select
                id="search-limit"
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm text-slate-800"
              >
                <option value={10}>10</option>
                <option value={20}>20</option>
                <option value={30}>30</option>
              </select>

              <button
                type="submit"
                disabled={searchQuery.isFetching || !inputQuery.trim()}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
              >
                {searchQuery.isFetching ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Search className="h-4 w-4" />
                )}
                Search
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Providers:
              </span>
              {PROVIDER_CHOICES.map((opt) => (
                <label
                  key={opt.key}
                  className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-700"
                >
                  <input
                    type="checkbox"
                    checked={selectedProviders.includes(opt.key)}
                    onChange={() => toggleProvider(opt.key)}
                    className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  {opt.label}
                </label>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
              <span>Examples:</span>
              {EXAMPLE_QUERIES.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => {
                    setInputQuery(sample);
                    runSearch(sample, 1);
                  }}
                  className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700 hover:bg-indigo-50 hover:text-indigo-700"
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>
        </form>

        <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs text-amber-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>
            {data?.legal_disclaimer ??
              "Preliminary keyword search results and algorithmic relevance estimates do not establish legal novelty, patentability, infringement, or freedom-to-operate."}
          </span>
        </div>
      </section>

      {(validationError || searchQuery.isError) && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {validationError ??
            extractApiErrorMessage(searchQuery.error, "Standalone search failed.")}
        </div>
      )}

      {!submittedParams && !searchQuery.isFetching && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <FileSearch className="mx-auto h-10 w-10 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            Search Patents &amp; Academic Prior Art
          </h2>
          <p className="mx-auto mt-1 max-w-lg text-sm text-slate-500">
            Enter keywords above or pick an example query to retrieve normalized publications and
            demo patent records with transparent provider statuses.
          </p>
        </div>
      )}

      {searchQuery.isFetching && (
        <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-14 text-sm text-slate-600">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Querying selected prior-art and research sources...
        </div>
      )}

      {!searchQuery.isFetching && data && (
        <div className="space-y-4">
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-sm text-slate-700">
                Found <strong className="text-slate-900">{data.total}</strong> deduplicated result
                {data.total === 1 ? "" : "s"} for{" "}
                <span className="font-medium text-indigo-700">&ldquo;{data.query}&rdquo;</span>
              </div>
              {data.total > 0 && (
                <div className="text-xs text-slate-500">
                  Page {data.page} of {data.total_pages}
                </div>
              )}
            </div>

            {data.provider_statuses.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {data.provider_statuses.map((st) => (
                  <ProviderStatusChip key={st.provider_key} item={st} />
                ))}
              </div>
            )}

            {data.warnings.length > 0 && (
              <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                <div className="font-semibold">Provider Notices:</div>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {data.warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {data.results.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
              <FileSearch className="mx-auto h-10 w-10 text-slate-400" />
              <h2 className="mt-3 text-base font-semibold text-slate-900">
                No Matching Prior-Art Records Found
              </h2>
              <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
                The enabled providers returned zero records for &ldquo;{data.query}&rdquo;. Try
                broader technical synonyms or enable additional providers above.
              </p>
            </div>
          ) : (
            <div className="grid gap-4">
              {data.results.map((item) => (
                <SearchResultCard
                  key={`${item.source}-${item.rank_order}-${item.title}`}
                  item={item}
                />
              ))}
            </div>
          )}

          {data.total > 0 && data.total_pages > 1 && (
            <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm">
              <button
                type="button"
                disabled={data.page <= 1 || searchQuery.isFetching}
                onClick={() => runSearch(data.query, data.page - 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </button>
              <span className="text-xs text-slate-600">
                Page {data.page} of {data.total_pages}
              </span>
              <button
                type="button"
                disabled={!data.has_more || searchQuery.isFetching}
                onClick={() => runSearch(data.query, data.page + 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
