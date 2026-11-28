import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { extractApiErrorMessage } from "../api/client";
import { createInvention } from "../api/inventionApi";
import { InventionForm } from "../components/InventionForm";
import { InventionPayload } from "../types/api";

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
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">New Invention Submission</h1>
        <p className="mt-1 text-sm text-slate-600">
          Enter your invention details below or save as a draft first to attach PDF, DOCX, or TXT
          documents.
        </p>

        <div className="mt-6">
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
      </div>
    </div>
  );
}
