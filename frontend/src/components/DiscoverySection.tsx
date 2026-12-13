import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Globe,
  Loader2,
  Search,
  ShieldAlert,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  discoverPriorArt,
  getSearchRunDetail,
  listInventionSearchRuns,
} from "../api/discoveryApi";
import { ProviderKey, ProviderRun, RankedSourceMatch } from "../types/api";

interface DiscoverySectionProps {
  inventionId: string;
}

const PROVIDER_OPTIONS: { key: ProviderKey; label: string }[] = [
  { key: "openalex", label: "OpenAlex" },
  { key: "crossref", label: "Crossref" },
  { key: "arxiv", label: "arXiv" },
  { key: "demo_patent_corpus", label: "Demo Patent Corpus" },
];

function ProviderBadge({ provider, isDemo }: { provider: string; isDemo: boolean }) {
  const labels: Record<string, string> = {
    openalex: "OpenAlex",
    crossref: "Crossref",
    arxiv: "arXiv",
    demo_patent_corpus: "Demo Patent Corpus",
    patentsview: "PatentsView",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        isDemo
          ? "border border-amber-500/30 bg-amber-500/10 text-amber-200"
          : "border border-[#333333] bg-[#191919] text-[#D4D4D4]"
      }`}
    >
      <BookOpen className="h-3 w-3" />
      {labels[provider] ?? provider}
      {isDemo ? " (Demo Data)" : ""}
    </span>
  );
}

function ProviderRunPill({ run }: { run: ProviderRun }) {
  const isOk = run.status === "success" || run.status === "empty";
  const isWarn =
    run.status === "failed" || run.status === "timeout" || run.status === "rate_limited";
  return (
    <span
      title={run.error_detail ?? undefined}
      className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs ${
        isOk
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : isWarn
          ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
          : "border-[#292929] bg-[#191919] text-[#A3A3A3]"
      }`}
    >
      {isOk ? (
        <CheckCircle2 className="h-3.5 w-3.5" />
      ) : (
        <AlertTriangle className="h-3.5 w-3.5" />
      )}
      <span className="font-medium">{run.provider_key}</span>: {run.status} ({run.results_count})
    </span>
  );
}

function SourceResultCard({ match }: { match: RankedSourceMatch }) {
  const { source } = match;
  const bandColor =
    match.relevance_band === "High"
      ? "bg-[#F5F5F5] text-[#080808] border-[#F5F5F5]"
      : match.relevance_band === "Moderate"
      ? "bg-[#C9A66B]/15 text-[#F5C27A] border-[#C9A66B]/30"
      : "bg-[#191919] text-[#A3A3A3] border-[#292929]";

  return (
    <article className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-xs font-semibold text-[#D4D4D4]">
            #{match.rank_order}
          </span>
          <ProviderBadge provider={source.source_provider} isDemo={source.is_demo_data} />
          <span className="rounded-full border border-[#292929] bg-[#171717] px-2 py-0.5 text-[11px] font-medium capitalize text-[#A3A3A3]">
            {source.source_type.replace(/_/g, " ")}
          </span>
        </div>

        <div className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${bandColor}`}>
          Relevance Estimate: {match.relevance_percent}% ({match.relevance_band})
        </div>
      </div>

      <h4 className="mt-2.5 text-base font-semibold text-[#F5F5F5]">{source.title}</h4>

      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#A3A3A3]">
        {source.authors.length > 0 && (
          <span>
            Authors: {source.authors.slice(0, 4).join(", ")}
            {source.authors.length > 4 ? " et al." : ""}
          </span>
        )}
        {source.publication_date && <span>Published: {source.publication_date}</span>}
        {source.doi && <span>DOI: {source.doi}</span>}
        {!source.doi && source.publication_number && (
          <span>Ref: {source.publication_number}</span>
        )}
      </div>

      {source.abstract ? (
        <p className="mt-2.5 text-sm text-[#D4D4D4] line-clamp-4">{source.abstract}</p>
      ) : (
        <p className="mt-2 text-xs italic text-[#737373]">
          Abstract not provided by source API.
        </p>
      )}

      <div className="mt-3 rounded-xl border border-[#242424] bg-[#141414] p-2.5 text-xs text-[#A3A3A3]">
        <div className="font-medium text-[#F5F5F5]">{match.score_explanation}</div>
        <div className="mt-0.5 text-[11px] text-[#737373]">{match.score_label}</div>

        {(match.matched_features.length > 0 || match.matched_keywords.length > 0) && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {match.matched_features.map((mf) => (
              <span
                key={mf.feature_code}
                className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] font-medium text-[#C9A66B]"
              >
                {mf.feature_code}: {mf.feature_name}
              </span>
            ))}
            {match.matched_keywords.map((kw) => (
              <span
                key={kw}
                className="rounded border border-[#242424] bg-[#141414] px-2 py-0.5 text-[11px] text-[#A3A3A3]"
              >
                {kw}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between text-xs text-[#737373]">
        <span>Retrieved {new Date(source.retrieved_at).toLocaleString()}</span>
        {source.original_url ? (
          <a
            href={source.original_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-medium text-[#F5F5F5] hover:text-[#C9A66B]"
          >
            View Original Source
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : (
          <span className="italic text-[#737373]">No external URL provided</span>
        )}
      </div>
    </article>
  );
}

export function DiscoverySection({ inventionId }: DiscoverySectionProps) {
  const queryClient = useQueryClient();
  const [selectedProviders, setSelectedProviders] = useState<ProviderKey[]>([
    "openalex",
    "crossref",
    "arxiv",
    "demo_patent_corpus",
  ]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [showQueries, setShowQueries] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const runsQuery = useQuery({
    queryKey: ["invention-search-runs", inventionId],
    queryFn: () => listInventionSearchRuns(inventionId),
  });

  useEffect(() => {
    const items = runsQuery.data?.items ?? [];
    if (items.length > 0 && !selectedRunId) {
      setSelectedRunId(items[0].search_run_id);
    }
  }, [runsQuery.data, selectedRunId]);

  const runDetailQuery = useQuery({
    queryKey: ["search-run-detail", selectedRunId],
    queryFn: () => getSearchRunDetail(selectedRunId!),
    enabled: Boolean(selectedRunId),
  });

  const discoverMutation = useMutation({
    mutationFn: () => discoverPriorArt(inventionId, selectedProviders),
    onSuccess: (res) => {
      setActionError(null);
      setSelectedRunId(res.search_run_id);
      queryClient.setQueryData(["search-run-detail", res.search_run_id], res);
      void queryClient.invalidateQueries({ queryKey: ["invention-search-runs", inventionId] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Prior-art discovery failed."));
    },
  });

  const toggleProvider = (key: ProviderKey) => {
    setSelectedProviders((prev) =>
      prev.includes(key) ? prev.filter((p) => p !== key) : [...prev, key]
    );
  };

  const activeRun = runDetailQuery.data;

  return (
    <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">
            Preliminary Prior Art & Research Discovery
          </h2>
          <p className="text-xs text-[#737373]">
            Search OpenAlex, Crossref, arXiv, and the Demo Patent Corpus using generated invention
            queries.
          </p>
        </div>

        <button
          type="button"
          disabled={discoverMutation.isPending || selectedProviders.length === 0}
          onClick={() => discoverMutation.mutate()}
          className="ipr-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
        >
          {discoverMutation.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Search className="h-4 w-4" />
          )}
          <span>
            {discoverMutation.isPending ? "Searching Sources..." : "Discover Prior Art"}
          </span>
        </button>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-[#A3A3A3]">Sources:</span>
        {PROVIDER_OPTIONS.map((opt) => {
          const checked = selectedProviders.includes(opt.key);
          return (
            <label
              key={opt.key}
              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                checked
                  ? "border-[#525252] bg-[#1A1A1A] text-[#F5F5F5]"
                  : "border-[#242424] bg-[#0D0D0D] text-[#737373]"
              }`}
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => toggleProvider(opt.key)}
                className="rounded border-[#333333] bg-[#191919] text-[#F5F5F5]"
              />
              {opt.label}
            </label>
          );
        })}
      </div>

      {discoverMutation.isPending && (
        <div className="mt-4 rounded-xl border border-[#292929] bg-[#141414] p-4 text-sm text-[#F5F5F5]">
          <div className="flex items-center gap-2 font-medium">
            <Globe className="h-4 w-4 animate-pulse" />
            Querying selected external research and demo patent providers…
          </div>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {actionError}
        </div>
      )}

      {runsQuery.isLoading ? (
        <div className="mt-6 flex items-center gap-2 text-sm text-[#A3A3A3]">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading previous discovery runs…
        </div>
      ) : !activeRun && !discoverMutation.isPending ? (
        <div className="mt-6 rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-8 text-center text-sm text-[#A3A3A3]">
          No prior-art discovery runs yet. Click <strong>Discover Prior Art</strong> to search
          configured publications and demo patent records.
        </div>
      ) : null}

      {activeRun && (
        <div className="mt-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#242424] pb-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#F5F5F5]">
                Run Status: {activeRun.status}
              </span>
              <span className="text-xs font-medium text-[#A3A3A3]">
                {activeRun.total_sources_found} deduplicated result(s)
              </span>
            </div>
            <span className="text-xs text-[#737373]">
              {new Date(activeRun.created_at).toLocaleString()}
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            {activeRun.provider_runs.map((pr) => (
              <ProviderRunPill key={pr.run_id} run={pr} />
            ))}
          </div>

          {activeRun.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3.5 text-xs text-amber-200">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
                <div>
                  <strong className="block">Partial Provider Warnings:</strong>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {activeRun.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5 text-xs text-[#A3A3A3]">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
              <p>{activeRun.legal_disclaimer}</p>
            </div>
          </div>

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5">
            <button
              type="button"
              onClick={() => setShowQueries((v) => !v)}
              className="flex w-full items-center justify-between text-left text-xs font-semibold text-[#D4D4D4]"
            >
              <span>
                Generated Search Queries (System-Generated — Not Verified Source Records)
              </span>
              {showQueries ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </button>
            {showQueries && (
              <div className="mt-3 space-y-2 text-xs text-[#A3A3A3]">
                <div>
                  <strong>Primary Query:</strong>{" "}
                  <code className="rounded border border-[#292929] bg-[#171717] px-1.5 py-0.5 text-[#D4D4D4]">
                    {activeRun.generated_queries.primary_query}
                  </code>
                </div>
                {activeRun.generated_queries.exact_phrase_queries.length > 0 && (
                  <div>
                    <strong>Exact Phrases:</strong>{" "}
                    {activeRun.generated_queries.exact_phrase_queries.join(" • ")}
                  </div>
                )}
                {activeRun.generated_queries.synonym_expanded_queries.length > 0 && (
                  <div>
                    <strong>Synonym Expansions:</strong>{" "}
                    {activeRun.generated_queries.synonym_expanded_queries.join(" • ")}
                  </div>
                )}
                {activeRun.generated_queries.technical_concept_queries.length > 0 && (
                  <div>
                    <strong>Concept Queries:</strong>{" "}
                    {activeRun.generated_queries.technical_concept_queries.join(" • ")}
                  </div>
                )}
              </div>
            )}
          </div>

          {activeRun.results.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-6 text-center text-sm text-[#A3A3A3]">
              No matching publications were returned by the selected providers for these queries.
            </div>
          ) : (
            <div className="space-y-3">
              {activeRun.results.map((match) => (
                <SourceResultCard key={match.match_id} match={match} />
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
