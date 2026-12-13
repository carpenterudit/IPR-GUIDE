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
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5" />
        Completed
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-rose-500/30 bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-300">
        <AlertCircle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  if (status === "processing") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#333333] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#C9A66B]">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Processing
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-xs font-medium text-[#A3A3A3]">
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
    <section className="rounded-2xl border border-[#292929] bg-[#111111] p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">Supporting Documents</h2>
          <p className="text-xs text-[#A3A3A3]">
            Upload PDF, DOCX, or TXT files (max 10 MB). Text is extracted automatically for review.
          </p>
        </div>

        <label className="ipr-btn-primary inline-flex cursor-pointer items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold">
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
          className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {uploadError}
        </div>
      )}

      {uploadSuccess && (
        <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          {uploadSuccess}
        </div>
      )}

      <div className="mt-5 space-y-3">
        {documents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#2E2E2E] bg-[#0D0D0D] p-6 text-center text-sm text-[#A3A3A3]">
            No documents uploaded yet. Upload a technical specification, whitepaper, or notes file.
          </div>
        ) : (
          documents.map((doc) => {
            const isExpanded = expandedDocId === doc.document_id;
            return (
              <div
                key={doc.document_id}
                className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <FileText className="mt-0.5 h-5 w-5 text-[#C9A66B]" />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-[#F5F5F5]">{doc.file_name}</span>
                        <StatusBadge status={doc.extraction_status} />
                      </div>
                      <p className="mt-1 text-xs text-[#737373]">
                        {doc.file_type.toUpperCase()} • {(doc.file_size_bytes / 1024).toFixed(1)} KB
                        {doc.page_count ? ` • ${doc.page_count} page(s)` : ""} • SHA-256:{" "}
                        <code className="rounded border border-[#292929] bg-[#171717] px-1.5 py-0.5 text-[11px] text-[#D4D4D4]">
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
                        className="rounded-lg border border-[#292929] bg-[#171717] px-2.5 py-1 text-xs font-medium text-[#F5F5F5] hover:bg-[#202020]"
                      >
                        {isExpanded ? "Hide Extracted Text" : "View Extracted Text"}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={deleteMutation.isPending}
                      onClick={() => deleteMutation.mutate(doc.document_id)}
                      aria-label={`Delete ${doc.file_name}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-500/25 bg-rose-500/10 px-2.5 py-1 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  </div>
                </div>

                {doc.extraction_error && (
                  <p className="mt-2 rounded-lg border border-rose-500/25 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                    <strong>Extraction error:</strong> {doc.extraction_error}
                  </p>
                )}

                {isExpanded && doc.extracted_text && (
                  <pre className="document-preview mt-3 max-h-72 overflow-y-auto whitespace-pre-wrap rounded-xl border border-[#E5E5E5] bg-white p-4 font-mono text-xs leading-relaxed text-[#171717]">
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
