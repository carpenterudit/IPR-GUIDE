import { FormEvent, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Ban,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  FileSearch,
  FileText,
  Info,
  Loader2,
  Search,
  ShieldAlert,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { searchStandalonePriorArt } from "../api/discoveryApi";
import {
  ProviderKey,
  StandaloneProviderStatus,
  StandaloneSearchResultItem,
} from "../types/api";

const PROVIDER_CHOICES: { key: ProviderKey; label: string }[] = [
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
    success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
    empty: "border-[#292929] bg-[#171717] text-[#A3A3A3]",
    failed: "border-rose-500/30 bg-rose-500/10 text-rose-300",
    rate_limited: "border-amber-500/30 bg-amber-500/10 text-amber-200",
    disabled: "border-[#242424] bg-[#121212] text-[#737373]",
    timeout: "border-amber-500/30 bg-amber-500/10 text-amber-200",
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

function SearchResultRow({ item }: { item: StandaloneSearchResultItem }) {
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

  const bandClass =
    item.relevance_band === "High"
      ? "border-[#BBA47A]/40 bg-[#BBA47A]/15 text-[#D2C5AE]"
      : item.relevance_band === "Moderate"
      ? "border-[#333333] bg-[#191919] text-[#E5E5E5]"
      : "border-[#242424] bg-[#121212] text-[#858585]";

  return (
    <article className="ipr-row-interactive group -mx-3 rounded-xl px-3 py-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex min-w-0 flex-1 items-start gap-4">
          <span className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#242424] bg-[#121212] text-[#858585] transition group-hover:border-[#3A3A3A] group-hover:text-[#F5F5F5]">
            <FileText className="h-4 w-4" />
          </span>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-[#858585]">
              <span>#{item.rank_order}</span>
              {item.publication_number && <span>{item.publication_number}</span>}
              {item.doi && <span>DOI: {item.doi}</span>}
              {item.publication_date && <span>{item.publication_date}</span>}
              <span className="font-sans text-[#737373]">
                {providerLabel}
                {item.is_demo_data ? " (Demo Data)" : ""}
              </span>
            </div>

            <h3 className="mt-1.5 text-base font-semibold text-[#F5F5F5]">{item.title}</h3>

            {item.authors.length > 0 && (
              <p className="mt-1 text-xs text-[#858585]">
                {item.authors.slice(0, 4).join(", ")}
                {item.authors.length > 4 ? " et al." : ""}
              </p>
            )}

            {item.abstract ? (
              <p className="mt-2.5 line-clamp-3 text-sm leading-relaxed text-[#A3A3A3]">
                {item.abstract}
              </p>
            ) : (
              <p className="mt-2 text-xs italic text-[#737373]">
                Abstract not provided by upstream source.
              </p>
            )}

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <span className="rounded border border-[#242424] bg-[#121212] px-2.5 py-0.5 text-[11px] capitalize text-[#A3A3A3]">
                {item.document_type.replace(/_/g, " ")}
              </span>
              <span className={`rounded border px-2.5 py-0.5 text-[11px] font-medium ${bandClass}`}>
                Relevance Estimate: {item.relevance_percent}% ({item.relevance_band})
              </span>
              {item.matched_keywords.slice(0, 4).map((kw) => (
                <span
                  key={kw}
                  className="rounded border border-[#202020] bg-[#121212] px-2 py-0.5 text-[11px] text-[#858585]"
                >
                  {kw}
                </span>
              ))}
            </div>

            <p className="mt-2 text-[11px] text-[#737373]">
              {item.score_explanation} &mdash; {item.score_label}
            </p>

            {item.metadata_limitations.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {item.metadata_limitations.map((lim) => (
                  <span
                    key={lim}
                    className="rounded border border-amber-500/25 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-200"
                  >
                    {lim}
                  </span>
                ))}
              </div>
            )}

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[#737373]">
              <span>Retrieved {new Date(item.retrieved_at).toLocaleString()}</span>
              {isSafeHttpUrl(item.source_url) ? (
                <a
                  href={item.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-medium text-[#E5E5E5] transition hover:text-[#BBA47A]"
                >
                  View Original Source
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              ) : (
                <span className="italic text-[#737373]">No valid external URL provided</span>
              )}
            </div>
          </div>
        </div>

        {isSafeHttpUrl(item.source_url) && (
          <a
            href={item.source_url}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Open ${item.title}`}
            className="hidden h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-transparent text-[#737373] transition group-hover:border-[#292929] group-hover:text-[#F5F5F5] sm:inline-flex"
          >
            <ArrowUpRight className="h-4 w-4" />
          </a>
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
  const [filtersOpen, setFiltersOpen] = useState(true);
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
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 lg:px-10">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            Public document research
          </p>
          <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[34px]">
            Prior-art search
          </h1>
          <h2 className="sr-only">Standalone Patent &amp; Research Search</h2>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Search public patents and scholarly records across OpenAlex, Crossref, arXiv, and the
            Demo Patent Corpus.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setFiltersOpen((prev) => !prev)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#242424] bg-[#121212] px-3.5 py-2 text-xs font-medium text-[#D4D4D4] transition hover:border-[#404040] hover:text-[#F5F5F5]"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Filters
        </button>
      </div>

      {/* Primary Search Input Bar */}
      <section className="space-y-4">
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="flex items-center gap-2 rounded-[12px] border border-[#292929] bg-[#121212] p-1.5 transition focus-within:border-[#404040]">
            <Search className="ml-3 h-4 w-4 shrink-0 text-[#737373]" />
            <label htmlFor="patent-search-input" className="sr-only">
              Search technical keywords
            </label>
            <input
              id="patent-search-input"
              type="search"
              maxLength={300}
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
              placeholder="Search technical keywords, mechanisms, or domain concepts..."
              className="min-w-0 flex-1 bg-transparent px-2 py-2 text-sm text-[#F5F5F5] placeholder-[#737373] focus:outline-none"
            />
            {inputQuery && (
              <button
                type="button"
                aria-label="Clear search query"
                onClick={() => {
                  setInputQuery("");
                  setValidationError(null);
                }}
                className="rounded-md p-1.5 text-[#737373] transition hover:bg-[#202020] hover:text-[#F5F5F5]"
              >
                <X className="h-4 w-4" />
              </button>
            )}
            <button
              type="submit"
              disabled={searchQuery.isFetching || !inputQuery.trim()}
              className="group/btn inline-flex shrink-0 items-center gap-1.5 rounded-[8px] bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] transition-all duration-150 hover:bg-white active:scale-[0.97] disabled:opacity-50"
            >
              {searchQuery.isFetching ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <>
                  <span>Search</span>
                  <ArrowRight className="h-3.5 w-3.5 transition-transform duration-150 group-hover/btn:translate-x-0.5" />
                </>
              )}
            </button>
          </div>

          {filtersOpen && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-[12px] border border-[#202020] bg-[#121212] px-4 py-3">
              <div className="flex flex-wrap items-center gap-3">
                <span className="text-[11px] font-medium uppercase tracking-wider text-[#737373]">
                  Providers
                </span>
                {PROVIDER_CHOICES.map((opt) => (
                  <label
                    key={opt.key}
                    className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-[#D4D4D4]"
                  >
                    <input
                      type="checkbox"
                      checked={selectedProviders.includes(opt.key)}
                      onChange={() => toggleProvider(opt.key)}
                      className="rounded border-[#333333] bg-[#191919]"
                    />
                    {opt.label}
                  </label>
                ))}
              </div>

              <div className="flex items-center gap-2">
                <label htmlFor="search-limit" className="text-xs text-[#858585]">
                  Per page
                </label>
                <select
                  id="search-limit"
                  value={limit}
                  onChange={(e) => setLimit(Number(e.target.value))}
                  className="rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1 text-xs text-[#F5F5F5] focus:border-[#404040] focus:outline-none"
                >
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={30}>30</option>
                </select>
              </div>
            </div>
          )}
        </form>

        <div className="flex flex-wrap items-center gap-2 text-xs text-[#737373]">
          <span>Sample queries:</span>
          {EXAMPLE_QUERIES.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setInputQuery(sample);
                runSearch(sample, 1);
              }}
              className="rounded-md border border-[#242424] bg-[#121212] px-2.5 py-1 text-xs text-[#A3A3A3] transition-all duration-150 hover:-translate-y-0.5 hover:border-[#404040] hover:text-[#F5F5F5] active:translate-y-0"
            >
              {sample}
            </button>
          ))}
        </div>

        <div className="flex items-start gap-2 rounded-[10px] border border-[#202020] bg-[#121212] px-3.5 py-2.5 text-xs text-[#858585]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#BBA47A]" />
          <span>
            {data?.legal_disclaimer ??
              "Preliminary keyword search results and algorithmic relevance estimates do not establish legal novelty, patentability, infringement, or freedom-to-operate."}
          </span>
        </div>
      </section>

      {(validationError || searchQuery.isError) && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {validationError ??
            extractApiErrorMessage(searchQuery.error, "Standalone search failed.")}
        </div>
      )}

      {!submittedParams && !searchQuery.isFetching && (
        <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] p-12 text-center">
          <FileSearch className="mx-auto h-9 w-9 text-[#525252]" />
          <h3 className="mt-3 text-base font-semibold text-[#F5F5F5]">
            Search Patents &amp; Academic Prior Art
          </h3>
          <p className="mx-auto mt-1 max-w-lg text-sm text-[#858585]">
            Enter keywords above or pick a sample query to retrieve normalized publications and demo
            patent records with transparent provider statuses.
          </p>
        </div>
      )}

      {searchQuery.isFetching && (
        <div className="flex items-center justify-center gap-2 rounded-[14px] border border-[#242424] bg-[#121212] py-14 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Querying selected prior-art and research sources...
        </div>
      )}

      {!searchQuery.isFetching && data && (
        <div className="space-y-4">
          <div className="space-y-3 border-b border-[#202020] pb-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-[#A3A3A3]">
                <strong className="text-[#F5F5F5]">{data.total}</strong> deduplicated result
                {data.total === 1 ? "" : "s"} for{" "}
                <span className="font-medium text-[#F5F5F5]">&ldquo;{data.query}&rdquo;</span>
              </p>
              {data.total > 0 && (
                <span className="text-xs text-[#737373]">
                  Page {data.page} of {data.total_pages}
                </span>
              )}
            </div>

            {data.provider_statuses.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {data.provider_statuses.map((st) => (
                  <ProviderStatusChip key={st.provider_key} item={st} />
                ))}
              </div>
            )}

            {data.warnings.length > 0 && (
              <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                <div className="font-semibold">Provider Notices:</div>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {data.warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {data.results.length === 0 ? (
            <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] p-12 text-center">
              <FileSearch className="mx-auto h-9 w-9 text-[#525252]" />
              <h3 className="mt-3 text-base font-semibold text-[#F5F5F5]">
                No Matching Prior-Art Records Found
              </h3>
              <p className="mx-auto mt-1 max-w-md text-sm text-[#858585]">
                The enabled providers returned zero records for &ldquo;{data.query}&rdquo;. Try
                broader technical synonyms or enable additional providers above.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-[#202020]">
              {data.results.map((item) => (
                <SearchResultRow
                  key={`${item.source}-${item.rank_order}-${item.title}`}
                  item={item}
                />
              ))}
            </div>
          )}

          {data.total > 0 && data.total_pages > 1 && (
            <div className="flex items-center justify-between border-t border-[#202020] pt-4 text-sm">
              <button
                type="button"
                disabled={data.page <= 1 || searchQuery.isFetching}
                onClick={() => runSearch(data.query, data.page - 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </button>
              <span className="text-xs text-[#858585]">
                Page {data.page} of {data.total_pages}
              </span>
              <button
                type="button"
                disabled={!data.has_more || searchQuery.isFetching}
                onClick={() => runSearch(data.query, data.page + 1)}
                className="inline-flex items-center gap-1 rounded-lg border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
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
