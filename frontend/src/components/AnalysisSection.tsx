import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bot,
  Cpu,
  Info,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import {
  analyzeInvention,
  getAnalysisDetail,
  listInventionAnalyses,
} from "../api/analysisApi";
import { extractApiErrorMessage } from "../api/client";
import { ExtractedFeature } from "../types/api";

interface AnalysisSectionProps {
  inventionId: string;
}

function ExtractionMethodBadge({
  method,
  isFallback,
  provider,
}: {
  method?: string | null;
  isFallback: boolean;
  provider?: string | null;
}) {
  if (isFallback || method === "deterministic") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs font-medium text-amber-200">
        <Cpu className="h-3.5 w-3.5" />
        Deterministic Fallback ({provider ?? "rule-based"})
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-[#333333] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#C9A66B]">
      <Bot className="h-3.5 w-3.5" />
      AI Extracted ({provider ?? "gemini"})
    </span>
  );
}

function FeatureCard({ feature }: { feature: ExtractedFeature }) {
  const confidencePct = Math.round((feature.confidence_score ?? 0) * 100);
  const isDeterministic = feature.extraction_method === "deterministic";

  return (
    <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded border border-[#292929] bg-[#191919] px-2 py-0.5 text-xs font-semibold text-[#C9A66B]">
            {feature.feature_code}
          </span>
          <h4 className="font-semibold text-[#F5F5F5]">{feature.feature_name}</h4>
          <span className="rounded-full border border-[#292929] bg-[#171717] px-2 py-0.5 text-[11px] font-medium capitalize text-[#A3A3A3]">
            {feature.feature_category.replace(/_/g, " ")}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
              isDeterministic
                ? "bg-amber-500/15 text-amber-200"
                : "bg-[#191919] text-[#F5F5F5]"
            }`}
          >
            {isDeterministic ? "Deterministic" : "AI"}
          </span>
          <span className="text-xs font-medium text-[#A3A3A3]">
            Confidence: {confidencePct}%
          </span>
        </div>
      </div>

      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#1C1C1C]">
        <div
          className={`h-full rounded-full ${
            isDeterministic ? "bg-[#C9A66B]" : "bg-[#F5F5F5]"
          }`}
          style={{ width: `${Math.min(100, Math.max(0, confidencePct))}%` }}
        />
      </div>

      <p className="mt-2.5 text-sm text-[#D4D4D4]">{feature.description}</p>

      {feature.evidence_text ? (
        <div className="mt-3 rounded-lg border border-[#242424] bg-[#141414] p-2.5 text-xs text-[#A3A3A3]">
          <div className="font-semibold text-[#D4D4D4]">
            Source Evidence{feature.source_reference ? ` (${feature.source_reference})` : ""}:
          </div>
          <blockquote className="mt-1 italic text-[#A3A3A3]">
            “{feature.evidence_text}”
          </blockquote>
        </div>
      ) : (
        <p className="mt-2 text-xs italic text-[#737373]">
          No verbatim source quote matched for this observation.
        </p>
      )}
    </div>
  );
}

export function AnalysisSection({ inventionId }: AnalysisSectionProps) {
  const queryClient = useQueryClient();
  const [selectedAnalysisId, setSelectedAnalysisId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [reusedNotice, setReusedNotice] = useState(false);

  const listQuery = useQuery({
    queryKey: ["invention-analyses", inventionId],
    queryFn: () => listInventionAnalyses(inventionId),
  });

  useEffect(() => {
    const items = listQuery.data?.items ?? [];
    if (items.length > 0 && !selectedAnalysisId) {
      setSelectedAnalysisId(items[0].analysis_id);
    }
  }, [listQuery.data, selectedAnalysisId]);

  const detailQuery = useQuery({
    queryKey: ["analysis-detail", selectedAnalysisId],
    queryFn: () => getAnalysisDetail(selectedAnalysisId!),
    enabled: Boolean(selectedAnalysisId),
  });

  const analyzeMutation = useMutation({
    mutationFn: (forceRerun: boolean) => analyzeInvention(inventionId, forceRerun),
    onSuccess: (res) => {
      setActionError(null);
      setReusedNotice(res.duplicate_reused);
      setSelectedAnalysisId(res.analysis_id);
      queryClient.setQueryData(["analysis-detail", res.analysis_id], res);
      void queryClient.invalidateQueries({ queryKey: ["invention-analyses", inventionId] });
    },
    onError: (err) => {
      setReusedNotice(false);
      setActionError(extractApiErrorMessage(err, "Feature extraction failed."));
    },
  });

  const active = detailQuery.data;
  const structured = active?.structured_extraction;

  return (
    <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">
            AI / NLP Technical Feature Extraction
          </h2>
          <p className="text-xs text-[#737373]">
            Extract structured technical features, components, mechanisms, and documentation gaps.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={analyzeMutation.isPending}
            onClick={() => analyzeMutation.mutate(false)}
            className="ipr-btn-primary inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
          >
            {analyzeMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            <span>
              {analyzeMutation.isPending ? "Analyzing Invention..." : "Analyze Invention"}
            </span>
          </button>

          {active && (
            <button
              type="button"
              disabled={analyzeMutation.isPending}
              onClick={() => analyzeMutation.mutate(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-2 text-sm font-medium text-[#F5F5F5] hover:bg-[#202020] disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Re-run
            </button>
          )}
        </div>
      </div>

      {analyzeMutation.isPending && (
        <div className="mt-4 rounded-xl border border-[#292929] bg-[#141414] p-4 text-sm text-[#F5F5F5]">
          <div className="flex items-center gap-2 font-medium">
            <Loader2 className="h-4 w-4 animate-spin" />
            Running technical feature extraction pipeline…
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#1C1C1C]">
            <div className="h-full w-2/3 animate-pulse rounded-full bg-[#F5F5F5]" />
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

      {reusedNotice && active && (
        <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#292929] bg-[#141414] px-4 py-2.5 text-xs text-[#A3A3A3]">
          <Info className="h-4 w-4 shrink-0" />
          <span>
            Reused matching completed analysis for unchanged invention/document input. Click{" "}
            <strong>Re-run</strong> to force a fresh extraction.
          </span>
        </div>
      )}

      {listQuery.isLoading ? (
        <div className="mt-6 flex items-center gap-2 text-sm text-[#A3A3A3]">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading previous analyses…
        </div>
      ) : !active && !analyzeMutation.isPending ? (
        <div className="mt-6 rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-8 text-center text-sm text-[#A3A3A3]">
          No feature extraction run yet. Add technical details or upload a document, then click{" "}
          <strong>Analyze Invention</strong>.
        </div>
      ) : null}

      {active && (
        <div className="mt-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#242424] pb-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium capitalize text-emerald-300">
                Status: {active.status} ({active.progress_percent}%)
              </span>
              <ExtractionMethodBadge
                method={active.extraction_method}
                isFallback={active.is_fallback}
                provider={active.llm_provider_used}
              />
              {active.completeness_score !== null && active.completeness_score !== undefined && (
                <span className="rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#D4D4D4]">
                  Documentation Readiness: {active.completeness_score}%
                </span>
              )}
            </div>
            <span className="text-xs text-[#737373]">
              {new Date(active.created_at).toLocaleString()}
            </span>
          </div>

          {active.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3.5 text-xs text-amber-200">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
                <div className="space-y-1">
                  {active.warnings.map((w, i) => (
                    <p key={i}>{w}</p>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3.5 text-xs text-[#A3A3A3]">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
              <p>{active.legal_disclaimer}</p>
            </div>
          </div>

          {structured && (
            <>
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                  Technical Summary
                </h3>
                <p className="mt-1 text-sm text-[#D4D4D4]">{structured.summary}</p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                    Technical Problem
                  </h3>
                  <p className="mt-1.5 text-sm text-[#D4D4D4]">
                    {structured.technical_problem}
                  </p>
                </div>

                <div className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                    Proposed Solution
                  </h3>
                  <p className="mt-1.5 text-sm text-[#D4D4D4]">
                    {structured.proposed_solution}
                  </p>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                  Working Mechanism
                </h3>
                <p className="mt-1 text-sm text-[#D4D4D4]">{structured.working_mechanism}</p>
              </div>

              {structured.components_and_functions.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                    Components & Functions
                  </h3>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {structured.components_and_functions.map((comp, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3 text-sm"
                      >
                        <div className="font-semibold text-[#F5F5F5]">
                          {comp.component_name}
                        </div>
                        <p className="mt-1 text-xs text-[#A3A3A3]">{comp.function}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {structured.component_relationships.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                    Component Relationships
                  </h3>
                  <ul className="mt-1.5 space-y-1 text-sm text-[#D4D4D4]">
                    {structured.component_relationships.map((rel, idx) => (
                      <li key={idx}>
                        <strong>{rel.source_component}</strong> →{" "}
                        <strong>{rel.target_component}</strong>: {rel.relationship}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                {structured.technical_keywords.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                      Technical Keywords
                    </h3>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {structured.technical_keywords.map((kw, idx) => (
                        <span
                          key={idx}
                          className="rounded-md border border-[#292929] bg-[#191919] px-2.5 py-1 text-xs font-medium text-[#D4D4D4]"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {structured.possible_applications.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
                      Possible Applications
                    </h3>
                    <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-[#D4D4D4]">
                      {structured.possible_applications.map((appItem, idx) => (
                        <li key={idx}>{appItem}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {structured.missing_or_unclear_info.length > 0 && (
                <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-200">
                    Missing or Unclear Technical Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-100">
                    {structured.missing_or_unclear_info.map((gap, idx) => (
                      <li key={idx}>{gap}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          <div>
            <h3 className="text-sm font-semibold text-[#F5F5F5]">
              Extracted Technical Features ({active.extracted_features.length})
            </h3>
            <div className="mt-3 grid gap-3">
              {active.extracted_features.map((feat) => (
                <FeatureCard key={feat.feature_id} feature={feat} />
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
