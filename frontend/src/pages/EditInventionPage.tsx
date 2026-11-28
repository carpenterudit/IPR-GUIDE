import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { getInvention, updateInvention } from "../api/inventionApi";
import { InventionForm } from "../components/InventionForm";
import { InventionPayload } from "../types/api";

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
      <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
        Loading invention...
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {extractApiErrorMessage(error, "Unable to load invention.")}
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">Edit Invention</h1>
        <p className="mt-1 text-sm text-slate-600">
          Update technical specifications, keywords, inventor metadata, or submit your draft.
        </p>

        <div className="mt-6">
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
      </div>
    </div>
  );
}
