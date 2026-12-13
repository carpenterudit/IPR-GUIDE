import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Compass, FileCheck2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { createInvention } from "../api/inventionApi";
import { extractApiErrorMessage } from "../api/client";
import { InventionForm } from "../components/InventionForm";
import type { InventionPayload } from "../types/api";

export function CreateInventionPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: (payload: InventionPayload) => createInvention(payload),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ["inventions"] });
      navigate(`/inventions/${created.invention_id}`);
    },
    onError: (err) => {
      setErrorMsg(extractApiErrorMessage(err, "Failed to create invention."));
    },
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6">
        <Link
          to="/inventions"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#A3A3A3] transition hover:text-[#F5F5F5]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Inventions
        </Link>
        <p className="mt-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#737373]">
          Disclosure Authoring
        </p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-[#F5F5F5]">
          New Invention Submission
        </h1>
        <p className="mt-1 text-sm text-[#A3A3A3]">
          Capture problem statement, technical architecture, advantages, and background prior art.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-2xl border border-[#292929] bg-[#111111] p-6 shadow-studio lg:col-span-8">
          <InventionForm
            isSubmitting={createMutation.isPending}
            errorMessage={errorMsg}
            onSubmit={async (payload) => {
              setErrorMsg(null);
              try {
                await createMutation.mutateAsync(payload);
              } catch {
                // Error message surfaced via mutation onError state
              }
            }}
            onCancel={() => navigate("/inventions")}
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
                Drafting Guidance
              </div>
            <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-[#A3A3A3]">
              <li className="flex items-start gap-2">
                <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#737373]" />
                <span>
                  Focus on concrete mechanisms, structural components, signal flows, or quantitative parameters rather than marketing claims.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#737373]" />
                <span>
                  Separating <strong className="text-[#D4D4D4]">Key Technical Features</strong> improves downstream AI feature extraction and prior-art query precision.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <FileCheck2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#737373]" />
                <span>
                  Save as a draft anytime; you can upload supporting PDF, DOCX, or TXT disclosures once created.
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
