import { ChangeEvent, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import { deleteDocument, uploadInventionDocument } from "../api/inventionApi";
import { DocumentMetadata, ExtractionStatus } from "../types/api";

interface DocumentUploadSectionProps {
  inventionId: string;
  documents: DocumentMetadata[];
}

const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_EXT = [".pdf", ".docx", ".txt"];

function StatusBadge({ status }: { status: ExtractionStatus }) {
  if (status === "completed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Completed
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700">
        <AlertCircle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Processing
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
      <Clock className="h-3.5 w-3.5" />
      Pending
    </span>
  );
}

export function DocumentUploadSection({
  inventionId,
  documents,
}: DocumentUploadSectionProps) {
  const queryClient = useQueryClient();
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [expandedDocId, setExpandedDocId] = useState<string | null>(null);

  const uploadMutation = useMutation({
    mutationFn: (file: File) => uploadInventionDocument(inventionId, file),
    onSuccess: (doc) => {
      setUploadError(null);
      setUploadSuccess(`Uploaded and extracted '${doc.file_name}' successfully.`);
      void queryClient.invalidateQueries({ queryKey: ["invention", inventionId] });
    },
    onError: (err) => {
      setUploadSuccess(null);
      setUploadError(extractApiErrorMessage(err, "Document upload failed."));
      void queryClient.invalidateQueries({ queryKey: ["invention", inventionId] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (documentId: string) => deleteDocument(documentId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["invention", inventionId] });
    },
  });

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setUploadError(null);
    setUploadSuccess(null);

    const lowerName = file.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lowerName.endsWith(ext))) {
      setUploadError("Only PDF, DOCX, and TXT files are supported.");
      return;
    }
    if (file.size === 0) {
      setUploadError("The selected file is empty.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setUploadError("File exceeds the 10 MB maximum size limit.");
      return;
    }

    uploadMutation.mutate(file);
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Supporting Documents</h2>
          <p className="text-xs text-slate-500">
            Upload PDF, DOCX, or TXT files (max 10 MB). Text is extracted automatically for review.
          </p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
          {uploadMutation.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <UploadCloud className="h-4 w-4" />
          )}
          <span>{uploadMutation.isPending ? "Uploading & Extracting..." : "Upload Document"}</span>
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            disabled={uploadMutation.isPending}
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
      </div>

      {uploadError && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {uploadError}
        </div>
      )}

      {uploadSuccess && (
        <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {uploadSuccess}
        </div>
      )}

      <div className="mt-5 space-y-3">
        {documents.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
            No documents uploaded yet. Upload a technical specification, whitepaper, or notes file.
          </div>
        ) : (
          documents.map((doc) => {
            const isExpanded = expandedDocId === doc.document_id;
            return (
              <div
                key={doc.document_id}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <FileText className="mt-0.5 h-5 w-5 text-indigo-600" />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-slate-900">{doc.file_name}</span>
                        <StatusBadge status={doc.extraction_status} />
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {doc.file_type.toUpperCase()} • {(doc.file_size_bytes / 1024).toFixed(1)} KB
                        {doc.page_count ? ` • ${doc.page_count} page(s)` : ""} • SHA-256:{" "}
                        <code className="rounded bg-slate-200/70 px-1 py-0.5 text-[11px]">
                          {doc.sha256_checksum.slice(0, 12)}…
                        </code>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {doc.extracted_text && (
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedDocId(isExpanded ? null : doc.document_id)
                        }
                        className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        {isExpanded ? "Hide Extracted Text" : "View Extracted Text"}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={deleteMutation.isPending}
                      onClick={() => deleteMutation.mutate(doc.document_id)}
                      aria-label={`Delete ${doc.file_name}`}
                      className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-white px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  </div>
                </div>

                {doc.extraction_error && (
                  <p className="mt-2 rounded bg-rose-50 px-3 py-2 text-xs text-rose-800">
                    <strong>Extraction error:</strong> {doc.extraction_error}
                  </p>
                )}

                {isExpanded && doc.extracted_text && (
                  <pre className="mt-3 max-h-64 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700">
                    {doc.extracted_text}
                  </pre>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
