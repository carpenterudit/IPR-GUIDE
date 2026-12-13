import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Compass, FileCheck2, Loader2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getInvention, updateInvention } from "../api/inventionApi";
import { extractApiErrorMessage } from "../api/client";
import { InventionForm } from "../components/InventionForm";
import type { InventionPayload } from "../types/api";

export function EditInventionPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["invention", id],
    queryFn: () => getInvention(id!),
    enabled: Boolean(id),
  });

  const updateMutation = useMutation({
    mutationFn: (payload: InventionPayload) => updateInvention(id!, payload),
    onSuccess: (updated) => {
      void queryClient.invalidateQueries({ queryKey: ["inventions"] });
      void queryClient.invalidateQueries({ queryKey: ["invention", id] });
      navigate(`/inventions/${updated.invention_id}`);
    },
    onError: (err) => {
      setErrorMsg(extractApiErrorMessage(err, "Failed to update invention."));
    },
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Loading invention disclosure...
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10">
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {extractApiErrorMessage(error, "Unable to load invention.")}
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6">
        <Link
          to={`/inventions/${data.invention_id}`}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#A3A3A3] transition hover:text-[#F5F5F5]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Disclosure
        </Link>
        <p className="mt-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#737373]">
          Disclosure Revision
        </p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-[#F5F5F5]">
          Edit Invention Disclosure
        </h1>
        <p className="mt-1 text-sm text-[#A3A3A3]">
          Update technical specifications before extracting features or comparing prior art.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-[#292929] bg-[#111111] p-6 shadow-studio lg:col-span-8">
          <InventionForm
            initial={data}
            isSubmitting={updateMutation.isPending}
            errorMessage={errorMsg}
            onSubmit={async (payload) => {
              setErrorMsg(null);
              try {
                await updateMutation.mutateAsync(payload);
              } catch {
                // Error message surfaced via mutation onError state
              }
            }}
            onCancel={() => navigate(`/inventions/${data.invention_id}`)}
          />
        </div>

        <aside className="space-y-4 lg:col-span-4">
          <div className="group overflow-hidden rounded-2xl border border-[#292929] bg-[#121212] transition-colors duration-200 hover:border-[#3A3A3A]">
            <div className="relative h-44 w-full overflow-hidden border-b border-[#202020] bg-[#0B0B0B]">
              <img
                src="/images/ipr/invention-drafting-desk.webp"
                alt="Technical sketch pad and drafting pencil on dark studio desk"
                loading="lazy"
                className="h-full w-full object-cover object-center transition-transform duration-700 ease-out group-hover:scale-[1.04]"
              />
            </div>
            <div className="p-5">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-[#A3A3A3]">
                <Compass className="h-3.5 w-3.5 text-[#BBA47A]" />
                Revision Notes
              </div>
            <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-[#A3A3A3]">
              <li className="flex items-start gap-2">
                <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#737373]" />
                <span>
                  Edits take effect immediately for subsequent feature analysis and comparison runs.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#737373]" />
                <span>
                  Use <strong className="text-[#D4D4D4]">Force re-run</strong> in the unified pipeline after substantial technical changes.
                </span>
              </li>
            </ul>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
