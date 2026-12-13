import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArrowLeft, Loader2, Pencil, Send, Trash2 } from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  deleteOrArchiveInvention,
  getInvention,
  updateInvention,
} from "../api/inventionApi";
import { DocumentUploadSection } from "../components/DocumentUploadSection";
import { UnifiedPipelineSection } from "../components/UnifiedPipelineSection";
import { AnalysisSection } from "../components/AnalysisSection";
import { DiscoverySection } from "../components/DiscoverySection";
import { ComparisonSection } from "../components/ComparisonSection";
import { ReportSection } from "../components/ReportSection";

export function InventionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [actionError, setActionError] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["invention", id],
    queryFn: () => getInvention(id!),
    enabled: Boolean(id),
  });

  const submitMutation = useMutation({
    mutationFn: () => updateInvention(id!, { status: "submitted" }),
    onSuccess: () => {
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["invention", id] });
      void queryClient.invalidateQueries({ queryKey: ["inventions"] });
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Unable to submit invention."));
    },
  });

  const removeMutation = useMutation({
    mutationFn: (archiveOnly: boolean) => deleteOrArchiveInvention(id!, archiveOnly),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["inventions"] });
      navigate("/inventions");
    },
    onError: (err) => {
      setActionError(extractApiErrorMessage(err, "Operation failed."));
    },
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Loading invention details...
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {extractApiErrorMessage(error, "Invention not found.")}
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/inventions"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#A3A3A3] transition hover:text-[#F5F5F5]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Inventions
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            to={`/inventions/${data.invention_id}/edit`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3.5 py-2 text-sm font-semibold text-[#F5F5F5] transition hover:border-[#333333] hover:bg-[#202020]"
          >
            <Pencil className="h-4 w-4" />
            Edit
          </Link>
          {data.status === "draft" && (
            <button
              type="button"
              disabled={submitMutation.isPending}
              onClick={() => submitMutation.mutate()}
              className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              Mark Submitted
            </button>
          )}
          {data.status !== "archived" && (
            <button
              type="button"
              disabled={removeMutation.isPending}
              onClick={() => removeMutation.mutate(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/25 bg-amber-500/10 px-3.5 py-2 text-sm font-semibold text-amber-200 transition hover:bg-amber-500/20"
            >
              <Archive className="h-4 w-4" />
              Archive
            </button>
          )}
          <button
            type="button"
            disabled={removeMutation.isPending}
            onClick={() => removeMutation.mutate(false)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3.5 py-2 text-sm font-semibold text-rose-200 transition hover:bg-rose-500/20"
          >
            <Trash2 className="h-4 w-4" />
            Delete
          </button>
        </div>
      </div>

      {actionError && (
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {actionError}
        </div>
      )}

      <section className="ipr-document-sheet rounded-2xl p-6 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E5E5E5] pb-5">
          <div>
            <span className="inline-block rounded-full border border-[#E5E5E5] bg-[#F5F5F5] px-2.5 py-0.5 text-xs font-semibold capitalize text-[#171717]">
              {data.status}
            </span>
            <h1 className="mt-2.5 text-2xl font-semibold tracking-tight text-[#111111]">{data.title}</h1>
            {data.technical_field && (
              <p className="mt-1 text-sm text-[#404040]">
                Technical Field: <strong className="font-semibold text-[#111111]">{data.technical_field}</strong>
              </p>
            )}
          </div>
          <div className="text-right text-xs text-[#525252]">
            <div>Created: {new Date(data.created_at).toLocaleString()}</div>
            <div>Updated: {new Date(data.updated_at).toLocaleString()}</div>
          </div>
        </div>

        <div className="mt-6 grid gap-5">
          {data.problem_statement && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Problem Statement
              </h2>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-[#262626]">
                {data.problem_statement}
              </p>
            </div>
          )}

          {data.proposed_solution && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Proposed Solution
              </h2>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-[#262626]">
                {data.proposed_solution}
              </p>
            </div>
          )}

          {data.description && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Detailed Description
              </h2>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-[#262626]">
                {data.description}
              </p>
            </div>
          )}

          {data.key_features && data.key_features.length > 0 && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Key Features
              </h2>
              <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm text-[#262626]">
                {data.key_features.map((feat, idx) => (
                  <li key={idx}>{feat}</li>
                ))}
              </ul>
            </div>
          )}

          {data.advantages && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Technical Advantages
              </h2>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-[#262626]">{data.advantages}</p>
            </div>
          )}

          {data.existing_technology && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Existing Technology / Background
              </h2>
              <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-[#262626]">
                {data.existing_technology}
              </p>
            </div>
          )}

          {data.keywords && data.keywords.length > 0 && (
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#525252]">
                Keywords
              </h2>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {data.keywords.map((kw, idx) => (
                  <span
                    key={idx}
                    className="rounded-lg border border-[#E5E5E5] bg-[#F5F5F5] px-2.5 py-1 text-xs font-medium text-[#171717]"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>

      <DocumentUploadSection
        inventionId={data.invention_id}
        documents={data.documents ?? []}
      />

      <UnifiedPipelineSection inventionId={data.invention_id} />

      <AnalysisSection inventionId={data.invention_id} />

      <DiscoverySection inventionId={data.invention_id} />

      <ComparisonSection inventionId={data.invention_id} />

      <ReportSection inventionId={data.invention_id} />
    </div>
  );
}
