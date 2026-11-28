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
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
        <Cpu className="h-3.5 w-3.5" />
        Deterministic Fallback ({provider ?? "rule-based"})
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
      <Bot className="h-3.5 w-3.5" />
      AI Extracted ({provider ?? "gemini"})
    </span>
  );
}

function FeatureCard({ feature }: { feature: ExtractedFeature }) {
  const confidencePct = Math.round((feature.confidence_score ?? 0) * 100);
  const isDeterministic = feature.extraction_method === "deterministic";

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800">
            {feature.feature_code}
          </span>
          <h4 className="font-semibold text-slate-900">{feature.feature_name}</h4>
          <span className="rounded-full bg-slate-200/80 px-2 py-0.5 text-[11px] font-medium capitalize text-slate-700">
            {feature.feature_category.replace(/_/g, " ")}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
              isDeterministic
                ? "bg-amber-100 text-amber-800"
                : "bg-indigo-100 text-indigo-800"
            }`}
          >
            {isDeterministic ? "Deterministic" : "AI"}
          </span>
          <span className="text-xs font-medium text-slate-600">
            Confidence: {confidencePct}%
          </span>
        </div>
      </div>

      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
        <div
          className={`h-full rounded-full ${
            isDeterministic ? "bg-amber-500" : "bg-indigo-600"
          }`}
          style={{ width: `${Math.min(100, Math.max(0, confidencePct))}%` }}
        />
      </div>

      <p className="mt-2.5 text-sm text-slate-700">{feature.description}</p>

      {feature.evidence_text ? (
        <div className="mt-3 rounded-md border border-slate-200 bg-white p-2.5 text-xs text-slate-600">
          <div className="font-semibold text-slate-700">
            Source Evidence{feature.source_reference ? ` (${feature.source_reference})` : ""}:
          </div>
          <blockquote className="mt-1 italic text-slate-600">
            “{feature.evidence_text}”
          </blockquote>
        </div>
      ) : (
        <p className="mt-2 text-xs italic text-slate-400">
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
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            AI / NLP Technical Feature Extraction
          </h2>
          <p className="text-xs text-slate-500">
            Extract structured technical features, components, mechanisms, and documentation gaps.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={analyzeMutation.isPending}
            onClick={() => analyzeMutation.mutate(false)}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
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
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className="h-4 w-4" />
              Re-run
            </button>
          )}
        </div>
      </div>

      {analyzeMutation.isPending && (
        <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-800">
          <div className="flex items-center gap-2 font-medium">
            <Loader2 className="h-4 w-4 animate-spin" />
            Running technical feature extraction pipeline…
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-indigo-200">
            <div className="h-full w-2/3 animate-pulse rounded-full bg-indigo-600" />
          </div>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {actionError}
        </div>
      )}

      {reusedNotice && active && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900">
          <Info className="h-4 w-4 shrink-0" />
          <span>
            Reused matching completed analysis for unchanged invention/document input. Click{" "}
            <strong>Re-run</strong> to force a fresh extraction.
          </span>
        </div>
      )}

      {listQuery.isLoading ? (
        <div className="mt-6 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading previous analyses…
        </div>
      ) : !active && !analyzeMutation.isPending ? (
        <div className="mt-6 rounded-lg border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-500">
          No feature extraction run yet. Add technical details or upload a document, then click{" "}
          <strong>Analyze Invention</strong>.
        </div>
      ) : null}

      {active && (
        <div className="mt-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium capitalize text-emerald-700">
                Status: {active.status} ({active.progress_percent}%)
              </span>
              <ExtractionMethodBadge
                method={active.extraction_method}
                isFallback={active.is_fallback}
                provider={active.llm_provider_used}
              />
              {active.completeness_score !== null && active.completeness_score !== undefined && (
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                  Documentation Readiness: {active.completeness_score}%
                </span>
              )}
            </div>
            <span className="text-xs text-slate-500">
              {new Date(active.created_at).toLocaleString()}
            </span>
          </div>

          {active.warnings.length > 0 && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
              <div className="flex items-start gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <div className="space-y-1">
                  {active.warnings.map((w, i) => (
                    <p key={i}>{w}</p>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-600" />
              <p>{active.legal_disclaimer}</p>
            </div>
          </div>

          {structured && (
            <>
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Technical Summary
                </h3>
                <p className="mt-1 text-sm text-slate-800">{structured.summary}</p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Technical Problem
                  </h3>
                  <p className="mt-1.5 text-sm text-slate-800">
                    {structured.technical_problem}
                  </p>
                </div>

                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Proposed Solution
                  </h3>
                  <p className="mt-1.5 text-sm text-slate-800">
                    {structured.proposed_solution}
                  </p>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Working Mechanism
                </h3>
                <p className="mt-1 text-sm text-slate-800">{structured.working_mechanism}</p>
              </div>

              {structured.components_and_functions.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Components & Functions
                  </h3>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {structured.components_and_functions.map((comp, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-slate-200 bg-white p-3 text-sm"
                      >
                        <div className="font-semibold text-slate-900">
                          {comp.component_name}
                        </div>
                        <p className="mt-1 text-xs text-slate-600">{comp.function}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {structured.component_relationships.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Component Relationships
                  </h3>
                  <ul className="mt-1.5 space-y-1 text-sm text-slate-700">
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
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Technical Keywords
                    </h3>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {structured.technical_keywords.map((kw, idx) => (
                        <span
                          key={idx}
                          className="rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {structured.possible_applications.length > 0 && (
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Possible Applications
                    </h3>
                    <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-slate-700">
                      {structured.possible_applications.map((appItem, idx) => (
                        <li key={idx}>{appItem}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {structured.missing_or_unclear_info.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-900">
                    Missing or Unclear Technical Information
                  </h3>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-950">
                    {structured.missing_or_unclear_info.map((gap, idx) => (
                      <li key={idx}>{gap}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          <div>
            <h3 className="text-sm font-semibold text-slate-900">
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
