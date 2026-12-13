import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeftRight,
  Bot,
  CheckCircle2,
  ClipboardList,
  Cpu,
  ExternalLink,
  FileSearch,
  GitCompare,
  HelpCircle,
  Info,
  Lightbulb,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  compareInvention,
  getComparisonDetail,
  listInventionComparisons,
  listInventionGaps,
  listInventionRecommendations,
} from "../api/comparisonApi";
import {
  ComparisonItem,
  DocumentationGap,
  FeatureComparisonItem,
  RecommendationItem,
  SeverityLevel,
} from "../types/api";

interface ComparisonSectionProps {
  inventionId: string;
}

function severityBadgeClass(level: SeverityLevel): string {
  if (level === "high") return "border-rose-500/30 bg-rose-500/10 text-rose-300";
  if (level === "medium") return "border-amber-500/30 bg-amber-500/10 text-amber-200";
  return "border-[#333333] bg-[#191919] text-[#D4D4D4]";
}

function bandBadgeClass(band: string): string {
  if (band === "High") return "border-[#F5F5F5]/25 bg-[#F5F5F5] text-[#080808]";
  if (band === "Moderate") return "border-[#C9A66B]/30 bg-[#C9A66B]/15 text-[#F5C27A]";
  return "border-[#292929] bg-[#191919] text-[#A3A3A3]";
}

function overlapStatusBadge(status: FeatureComparisonItem["overlap_status"]) {
  if (status === "similar") {
    return (
      <span className="rounded-full border border-[#F5F5F5]/25 bg-[#F5F5F5] px-2 py-0.5 text-[11px] font-semibold text-[#080808]">
        Similar Terms
      </span>
    );
  }
  if (status === "partially_overlapping") {
    return (
      <span className="rounded-full border border-[#C9A66B]/30 bg-[#C9A66B]/15 px-2 py-0.5 text-[11px] font-medium text-[#F5C27A]">
        Partial Overlap
      </span>
    );
  }
  if (status === "insufficient_source_detail") {
    return (
      <span className="rounded-full border border-[#333333] bg-[#191919] px-2 py-0.5 text-[11px] font-medium text-[#D4D4D4]">
        Insufficient Source Detail
      </span>
    );
  }
  return (
    <span className="rounded-full border border-[#242424] bg-[#141414] px-2 py-0.5 text-[11px] font-medium text-[#737373]">
      Not Evidenced in Source Abstract
    </span>
  );
}

function GapCard({ gap }: { gap: DocumentationGap }) {
  return (
    <article className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${severityBadgeClass(
              gap.severity
            )}`}
          >
            {gap.severity} severity
          </span>
          <span className="rounded-full border border-[#292929] bg-[#171717] px-2 py-0.5 text-[11px] font-medium capitalize text-[#D4D4D4]">
            {gap.category.replace(/_/g, " ")}
          </span>
          {gap.related_feature && (
            <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] font-medium text-[#C9A66B]">
              {gap.related_feature}
            </span>
          )}
        </div>

        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
            gap.detection_method === "ai"
              ? "border border-[#333333] bg-[#191919] text-[#F5F5F5]"
              : "border border-amber-500/30 bg-amber-500/10 text-amber-200"
          }`}
        >
          {gap.detection_method === "ai" ? (
            <>
              <Bot className="h-3 w-3" />
              AI Detected
            </>
          ) : (
            <>
              <Cpu className="h-3 w-3" />
              Deterministic Rubric
            </>
          )}
        </span>
      </div>

      <h4 className="mt-2 font-semibold text-[#F5F5F5]">{gap.gap_title}</h4>
      <p className="mt-1 text-sm text-[#D4D4D4]">{gap.description}</p>

      {gap.evidence_or_reason && (
        <div className="mt-2.5 text-xs text-[#A3A3A3]">
          <strong className="font-semibold text-[#F5F5F5]">Observed Basis:</strong>{" "}
          {gap.evidence_or_reason}
        </div>
      )}

      {gap.suggested_clarification_question && (
        <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-[#242424] bg-[#141414] p-2.5 text-xs text-[#D4D4D4]">
          <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
          <div>
            <span className="font-semibold text-[#F5F5F5]">Suggested Clarification Question: </span>
            {gap.suggested_clarification_question}
          </div>
        </div>
      )}
    </article>
  );
}

function RecommendationCard({ rec }: { rec: RecommendationItem }) {
  return (
    <article className="rounded-xl border border-[#242424] bg-[#111111] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${severityBadgeClass(
              rec.priority
            )}`}
          >
            {rec.priority} priority
          </span>
          <span className="rounded-full border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] font-medium capitalize text-[#D4D4D4]">
            {rec.recommendation_type.replace(/_/g, " ")}
          </span>
          {rec.related_feature && (
            <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] font-medium text-[#C9A66B]">
              {rec.related_feature}
            </span>
          )}
        </div>

        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
            rec.is_ai_generated
              ? "border border-[#333333] bg-[#191919] text-[#F5F5F5]"
              : "border border-[#242424] bg-[#141414] text-[#A3A3A3]"
          }`}
        >
          {rec.is_ai_generated ? (
            <>
              <Bot className="h-3 w-3" />
              AI-Generated Advice (Non-Legal)
            </>
          ) : (
            <>
              <Cpu className="h-3 w-3" />
              Rule-Based Suggestion
            </>
          )}
        </span>
      </div>

      <h4 className="mt-2 font-semibold text-[#F5F5F5]">{rec.title}</h4>
      <p className="mt-1 text-sm text-[#D4D4D4]">{rec.description}</p>

      {rec.grounded_in_sources.length > 0 && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs text-[#A3A3A3]">
          <span className="font-medium text-[#F5F5F5]">Grounded References:</span>
          {rec.grounded_in_sources.map((ref, idx) => (
            <span
              key={idx}
              className="rounded border border-[#242424] bg-[#141414] px-2 py-0.5 text-[11px] text-[#D4D4D4]"
            >
              {ref}
            </span>
          ))}
        </div>
      )}
    </article>
  );
}

export function ComparisonSection({ inventionId }: ComparisonSectionProps) {
  const queryClient = useQueryClient();
  const [selectedComparisonId, setSelectedComparisonId] = useState<string | null>(null);
  const [useEmbeddings, setUseEmbeddings] = useState(true);
  const [useGemini, setUseGemini] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [runWarnings, setRunWarnings] = useState<string[]>([]);
  const [reusedNotice, setReusedNotice] = useState(false);

  const comparisonsQuery = useQuery({
    queryKey: ["invention-comparisons", inventionId],
    queryFn: () => listInventionComparisons(inventionId),
  });

  const gapsQuery = useQuery({
    queryKey: ["invention-gaps", inventionId],
    queryFn: () => listInventionGaps(inventionId),
  });

  const recsQuery = useQuery({
    queryKey: ["invention-recommendations", inventionId],
    queryFn: () => listInventionRecommendations(inventionId),
  });

  useEffect(() => {
    const items = comparisonsQuery.data?.items ?? [];
    if (items.length > 0 && !selectedComparisonId) {
      setSelectedComparisonId(items[0].comparison_id);
    }
  }, [comparisonsQuery.data, selectedComparisonId]);

  const detailQuery = useQuery({
    queryKey: ["comparison-detail", selectedComparisonId],
    queryFn: () => getComparisonDetail(selectedComparisonId!),
    enabled: Boolean(selectedComparisonId),
  });

  const compareMutation = useMutation({
    mutationFn: (forceRerun: boolean) =>
      compareInvention(inventionId, {
        force_rerun: forceRerun,
        use_embeddings: useEmbeddings,
        use_gemini: useGemini,
      }),
    onSuccess: (res) => {
      setActionError(null);
      setRunWarnings(res.warnings);
      setReusedNotice(res.duplicate_reused);
      if (res.comparisons.length > 0) {
        setSelectedComparisonId(res.comparisons[0].comparison_id);
      }
      void queryClient.invalidateQueries({ queryKey: ["invention-comparisons", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-gaps", inventionId] });
      void queryClient.invalidateQueries({ queryKey: ["invention-recommendations", inventionId] });
      if (selectedComparisonId) {
        void queryClient.invalidateQueries({
          queryKey: ["comparison-detail", selectedComparisonId],
        });
      }
    },
    onError: (err) => {
      setReusedNotice(false);
      setActionError(extractApiErrorMessage(err, "Similarity comparison failed."));
    },
  });

  const comparisons: ComparisonItem[] = comparisonsQuery.data?.items ?? [];
  const gaps = gapsQuery.data?.items ?? [];
  const recs = recsQuery.data?.items ?? [];
  const activeDetail = detailQuery.data;

  const topScorePercent =
    comparisons.length > 0
      ? Math.max(...comparisons.map((c) => c.model_estimate_percent))
      : null;

  return (
    <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">
            Semantic Similarity, Feature Comparison & Technical Gaps
          </h2>
          <p className="mt-1 text-xs text-[#737373]">
            Compares invention features against discovered prior art using TF-IDF cosine baseline,
            optional embeddings, and 7-point gap detection.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={compareMutation.isPending}
            onClick={() => compareMutation.mutate(false)}
            className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold disabled:opacity-50"
          >
            {compareMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <GitCompare className="h-4 w-4" />
            )}
            {comparisons.length > 0 || gaps.length > 0
              ? "Run Comparison & Gap Check"
              : "Compare & Detect Gaps"}
          </button>

          {(comparisons.length > 0 || gaps.length > 0) && (
            <button
              type="button"
              disabled={compareMutation.isPending}
              onClick={() => compareMutation.mutate(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-sm font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Recompute
            </button>
          )}
        </div>
      </div>

      {/* Options row */}
      <div className="mt-3 flex flex-wrap items-center gap-4 text-xs text-[#D4D4D4]">
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={useEmbeddings}
            onChange={(e) => setUseEmbeddings(e.target.checked)}
            className="rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          Use configured semantic embeddings (falls back to TF-IDF if unavailable)
        </label>
        <label className="inline-flex cursor-pointer items-center gap-1.5">
          <input
            type="checkbox"
            checked={useGemini}
            onChange={(e) => setUseGemini(e.target.checked)}
            className="rounded border-[#333333] bg-[#191919] text-[#F5F5F5] focus:ring-[#F5F5F5]"
          />
          Include Gemini semantic analysis (only when explicitly enabled on server)
        </label>
      </div>

      {/* Mandatory non-legal disclaimer */}
      <div className="mt-4 flex items-start gap-2 rounded-xl border border-[#292929] bg-[#141414] px-3.5 py-2.5 text-xs text-[#A3A3A3]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
        <span>
          <strong>Algorithmic Research Estimate Only:</strong> Similarity percentages represent text
          and concept overlap with retrieved abstracts/titles, NOT a legal novelty percentage or
          patentability determination. Documentation gaps do not establish that an invention lacks
          novelty.
        </span>
      </div>

      {reusedNotice && (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-[#292929] bg-[#141414] px-3.5 py-2.5 text-xs text-[#D4D4D4]">
          <Info className="h-4 w-4 shrink-0 text-[#C9A66B]" />
          Reused cached comparison results matching your current invention and prior-art sources.
          Click &ldquo;Recompute&rdquo; to generate a new run.
        </div>
      )}

      {runWarnings.length > 0 && (
        <div className="mt-3 rounded-xl border border-amber-500/25 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4 text-[#C9A66B]" />
            Partial / Fallback Notices
          </div>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {runWarnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-200"
        >
          {actionError}
        </div>
      )}

      {/* Loading state */}
      {(comparisonsQuery.isLoading || gapsQuery.isLoading || recsQuery.isLoading) && (
        <div className="mt-6 flex items-center gap-2 text-sm text-[#A3A3A3]">
          <Loader2 className="h-4 w-4 animate-spin text-[#F5F5F5]" />
          Loading similarity comparisons and technical gaps...
        </div>
      )}

      {/* Empty state */}
      {!comparisonsQuery.isLoading &&
        comparisons.length === 0 &&
        gaps.length === 0 &&
        !compareMutation.isPending && (
          <div className="mt-5 rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-6 text-center text-sm text-[#A3A3A3]">
            No similarity comparisons or gap checks have been run yet. Run Prior Art Discovery
            above first, then click <strong>Compare &amp; Detect Gaps</strong>.
          </div>
        )}

      {/* Summary KPI strip */}
      {(comparisons.length > 0 || gaps.length > 0) && (
        <div className="mt-5 grid gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3">
            <div className="text-[11px] font-medium uppercase tracking-wide text-[#737373]">
              Top Model Estimate
            </div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">
              {topScorePercent !== null ? `${topScorePercent}%` : "N/A"}
            </div>
            <div className="text-[11px] text-[#737373]">Algorithmic similarity only</div>
          </div>

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3">
            <div className="text-[11px] font-medium uppercase tracking-wide text-[#737373]">
              Sources Compared
            </div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">{comparisons.length}</div>
            <div className="text-[11px] text-[#737373]">
              {comparisonsQuery.data?.latest_comparison_method ?? "deterministic"}
            </div>
          </div>

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3">
            <div className="text-[11px] font-medium uppercase tracking-wide text-[#737373]">
              Technical Gaps
            </div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">{gaps.length}</div>
            <div className="text-[11px] text-[#737373]">
              High: {gapsQuery.data?.high_count ?? 0} · Med: {gapsQuery.data?.medium_count ?? 0} ·
              Low: {gapsQuery.data?.low_count ?? 0}
            </div>
          </div>

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3">
            <div className="text-[11px] font-medium uppercase tracking-wide text-[#737373]">
              Recommendations
            </div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">{recs.length}</div>
            <div className="text-[11px] text-[#737373]">Documentation &amp; research steps</div>
          </div>
        </div>
      )}

      {/* Comparison History + Side-by-Side Comparison Workspace */}
      {comparisons.length > 0 && (
        <div className="mt-6 space-y-5">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
              Comparison History &amp; Ranked Prior-Art Matches ({comparisons.length})
            </h3>
            <div className="mt-2 grid gap-2 md:grid-cols-2">
              {comparisons.map((comp) => {
                const isSelected = comp.comparison_id === selectedComparisonId;
                return (
                  <button
                    key={comp.comparison_id}
                    type="button"
                    onClick={() => setSelectedComparisonId(comp.comparison_id)}
                    className={`rounded-xl border p-3 text-left transition ${
                      isSelected
                        ? "border-[#525252] bg-[#1A1A1A] ring-1 ring-[#F5F5F5]/20"
                        : "border-[#242424] bg-[#0D0D0D] hover:border-[#3A3A3A]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-[#D4D4D4]">
                        #{comp.rank_order} · {comp.source.source_provider}
                        {comp.source.is_demo_data ? " (Demo)" : ""}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${bandBadgeClass(
                          comp.similarity_band
                        )}`}
                      >
                        Est. {comp.model_estimate_percent}% ({comp.similarity_band})
                      </span>
                    </div>
                    <div className="mt-1 line-clamp-2 text-sm font-medium text-[#F5F5F5]">
                      {comp.source.title}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-[#737373]">
                      <span>Confidence: {comp.confidence_indicator}</span>
                      <span>·</span>
                      <span>{comp.comparison_method}</span>
                      <span>·</span>
                      <span>{new Date(comp.created_at).toLocaleString()}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Side-by-side detail viewer */}
          {detailQuery.isLoading && (
            <div className="flex items-center gap-2 text-xs text-[#A3A3A3]">
              <Loader2 className="h-4 w-4 animate-spin text-[#F5F5F5]" />
              Loading detailed feature comparison...
            </div>
          )}

          {activeDetail && (
            <div className="space-y-4 rounded-2xl border border-[#292929] bg-[#0D0D0D] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#242424] pb-3">
                <div className="flex items-center gap-2">
                  <ArrowLeftRight className="h-4 w-4 text-[#C9A66B]" />
                  <h3 className="text-base font-semibold text-[#F5F5F5]">
                    Side-by-Side Comparison: Rank #{activeDetail.rank_order}
                  </h3>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${bandBadgeClass(
                      activeDetail.similarity_band
                    )}`}
                  >
                    Overall Similarity Estimate: {activeDetail.model_estimate_percent}% (
                    {activeDetail.similarity_band})
                  </span>
                  <span className="rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs text-[#D4D4D4]">
                    Confidence: <strong className="capitalize">{activeDetail.confidence_indicator}</strong>
                  </span>
                  <span className="rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs text-[#D4D4D4]">
                    Method: {activeDetail.comparison_method}
                  </span>
                </div>
              </div>

              {/* Score component breakdown */}
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-[#242424] bg-[#141414] p-3 text-xs">
                  <div className="text-[#737373]">Feature-Level Similarity</div>
                  <div className="mt-1 text-base font-semibold text-[#F5F5F5]">
                    {Math.round((activeDetail.feature_similarity_score ?? 0) * 100)}%
                  </div>
                </div>
                <div className="rounded-xl border border-[#242424] bg-[#141414] p-3 text-xs">
                  <div className="text-[#737373]">Problem &amp; Solution Similarity</div>
                  <div className="mt-1 text-base font-semibold text-[#F5F5F5]">
                    {Math.round((activeDetail.problem_solution_score ?? 0) * 100)}%
                  </div>
                </div>
                <div className="rounded-xl border border-[#242424] bg-[#141414] p-3 text-xs">
                  <div className="text-[#737373]">Keywords &amp; Concepts Overlap</div>
                  <div className="mt-1 text-base font-semibold text-[#F5F5F5]">
                    {Math.round((activeDetail.keyword_concept_score ?? 0) * 100)}%
                  </div>
                </div>
              </div>

              {/* Side-by-Side cards: Invention vs Verified Source */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-[#242424] bg-[#111111] p-4">
                  <div className="text-xs font-semibold uppercase tracking-wide text-[#C9A66B]">
                    Your Invention Submission
                  </div>
                  <h4 className="mt-1 font-semibold text-[#F5F5F5]">
                    {activeDetail.invention_context.title}
                  </h4>
                  {activeDetail.invention_context.technical_field && (
                    <div className="mt-0.5 text-xs text-[#737373]">
                      Field: {activeDetail.invention_context.technical_field}
                    </div>
                  )}
                  {activeDetail.invention_context.problem_statement && (
                    <p className="mt-2 text-xs text-[#D4D4D4]">
                      <strong>Problem:</strong> {activeDetail.invention_context.problem_statement}
                    </p>
                  )}
                  {activeDetail.invention_context.proposed_solution && (
                    <p className="mt-2 text-xs text-[#D4D4D4]">
                      <strong>Solution:</strong> {activeDetail.invention_context.proposed_solution}
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-[#242424] bg-[#111111] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide text-[#C9A66B]">
                      Verified Source Metadata ({activeDetail.source.source_provider})
                    </span>
                    {activeDetail.source.is_demo_data && (
                      <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-200">
                        Demo Dataset
                      </span>
                    )}
                  </div>
                  <h4 className="mt-1 font-semibold text-[#F5F5F5]">
                    {activeDetail.source.title}
                  </h4>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#737373]">
                    {activeDetail.source.authors.length > 0 && (
                      <span>{activeDetail.source.authors.slice(0, 3).join(", ")}</span>
                    )}
                    {activeDetail.source.publication_date && (
                      <span>{activeDetail.source.publication_date}</span>
                    )}
                    {(activeDetail.source.doi || activeDetail.source.publication_number) && (
                      <span>
                        {activeDetail.source.doi ?? activeDetail.source.publication_number}
                      </span>
                    )}
                  </div>
                  {activeDetail.source.abstract ? (
                    <p className="mt-2 text-xs text-[#D4D4D4] line-clamp-5">
                      {activeDetail.source.abstract}
                    </p>
                  ) : (
                    <p className="mt-2 text-xs italic text-[#737373]">
                      Abstract was not supplied by the upstream API.
                    </p>
                  )}
                  {activeDetail.source.original_url && (
                    <a
                      href={activeDetail.source.original_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-[#F5F5F5] hover:text-[#C9A66B]"
                    >
                      Open Verified Source <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                  )}
                </div>
              </div>

              {/* Comparison narrative */}
              <div className="rounded-xl border border-[#242424] bg-[#111111] p-3.5 text-sm text-[#D4D4D4]">
                <div className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                  Comparison Explanation ({activeDetail.provider_used ?? "algorithmic"})
                </div>
                <p className="mt-1">{activeDetail.findings}</p>
              </div>

              {/* Feature-by-feature table/cards */}
              {activeDetail.feature_comparisons.length > 0 && (
                <div>
                  <h4 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                    Feature-Level Comparison ({activeDetail.feature_comparisons.length})
                  </h4>
                  <div className="mt-2 space-y-2.5">
                    {activeDetail.feature_comparisons.map((fc) => (
                      <div
                        key={fc.feature_code}
                        className="rounded-xl border border-[#242424] bg-[#111111] p-3.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-xs font-semibold text-[#C9A66B]">
                              {fc.feature_code}
                            </span>
                            <span className="font-medium text-[#F5F5F5]">{fc.feature_name}</span>
                            {overlapStatusBadge(fc.overlap_status)}
                          </div>
                          <span className="text-xs font-semibold text-[#F5F5F5]">
                            Feature Similarity: {Math.round(fc.similarity_score * 100)}%
                          </span>
                        </div>
                        <p className="mt-1.5 text-xs text-[#D4D4D4]">{fc.explanation}</p>
                        {fc.matched_terms.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {fc.matched_terms.map((t) => (
                              <span
                                key={t}
                                className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] text-[#D4D4D4]"
                              >
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                        {fc.source_evidence && (
                          <blockquote className="mt-2 rounded border-l-2 border-[#C9A66B] bg-[#171717] px-3 py-1.5 text-xs italic text-[#A3A3A3]">
                            &ldquo;{fc.source_evidence}&rdquo;
                            {fc.evidence_reference ? (
                              <span className="not-italic text-[11px] text-[#737373]">
                                {" "}
                                — {fc.evidence_reference}
                              </span>
                            ) : null}
                          </blockquote>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Differing features & Further investigation */}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-[#242424] bg-[#111111] p-4">
                  <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-400">
                    <CheckCircle2 className="h-4 w-4" />
                    Differing / Unmatched Technical Aspects
                  </h4>
                  {activeDetail.differing_features.length > 0 ? (
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[#D4D4D4]">
                      {activeDetail.differing_features.map((d, idx) => (
                        <li key={idx}>{d}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-xs text-[#737373]">
                      No distinct differing elements flagged against this abstract alone.
                    </p>
                  )}
                </div>

                <div className="rounded-xl border border-[#242424] bg-[#111111] p-4">
                  <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#A3A3A3]">
                    <FileSearch className="h-4 w-4" />
                    Verified Source Evidence Viewer
                  </h4>
                  {activeDetail.evidence_references.length > 0 ? (
                    <div className="mt-2 space-y-2">
                      {activeDetail.evidence_references.map((ev, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-[#242424] bg-[#171717] p-2.5 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2 font-medium text-[#F5F5F5]">
                            <span>
                              {ev.provider ?? "Source"}{" "}
                              {ev.publication_number_or_doi
                                ? `(${ev.publication_number_or_doi})`
                                : ""}
                            </span>
                            <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                              {ev.verified ? "Verified Quote" : "Unverified"}
                            </span>
                          </div>
                          <blockquote className="mt-1 italic text-[#A3A3A3]">
                            &ldquo;{ev.excerpt}&rdquo;
                          </blockquote>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-2 text-xs italic text-[#737373]">
                      No verbatim evidence excerpt matched in retrieved title/abstract.
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Technical Gap Cards */}
      {gaps.length > 0 && (
        <div className="mt-7 border-t border-[#242424] pt-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-base font-semibold text-[#F5F5F5]">
              <ClipboardList className="h-5 w-5 text-[#C9A66B]" />
              Technical Documentation Gaps ({gaps.length})
            </h3>
            <span className="text-xs text-[#737373]">
              Missing details identify research questions, not lack of legal novelty.
            </span>
          </div>
          <div className="mt-3 grid gap-3">
            {gaps.map((gap) => (
              <GapCard key={gap.gap_id} gap={gap} />
            ))}
          </div>
        </div>
      )}

      {/* Practical Recommendations */}
      {recs.length > 0 && (
        <div className="mt-7 border-t border-[#242424] pt-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-base font-semibold text-[#F5F5F5]">
              <Lightbulb className="h-5 w-5 text-[#C9A66B]" />
              Practical Documentation &amp; Research Recommendations ({recs.length})
            </h3>
            <span className="text-xs text-[#737373]">
              Non-legal suggestions to strengthen technical clarity
            </span>
          </div>
          <div className="mt-3 grid gap-3">
            {recs.map((rec) => (
              <RecommendationCard key={rec.recommendation_id} rec={rec} />
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
