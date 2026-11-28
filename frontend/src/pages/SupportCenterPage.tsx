import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  LifeBuoy,
  Loader2,
  MessageSquarePlus,
  Paperclip,
  Send,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  createSupportTicket,
  getSupportTicketDetail,
  listMySupportTickets,
  replyToSupportTicket,
  uploadTicketAttachment,
} from "../api/supportApi";
import { TicketCategory, TicketPriority } from "../types/api";

const CATEGORIES: TicketCategory[] = [
  "Account",
  "Invention Submission",
  "AI Analysis",
  "Prior-Art Discovery",
  "Similarity Comparison",
  "PDF Reports",
  "Technical Issue",
  "Other",
];

const PRIORITIES: TicketPriority[] = ["low", "medium", "high", "urgent"];

export function SupportCenterPage() {
  const queryClient = useQueryClient();
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<TicketCategory>("Technical Issue");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [replyBody, setReplyBody] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [successNotice, setSuccessNotice] = useState<string | null>(null);

  const ticketsQuery = useQuery({
    queryKey: ["my-support-tickets"],
    queryFn: () => listMySupportTickets({ limit: 50 }),
  });

  useEffect(() => {
    const items = ticketsQuery.data?.items ?? [];
    if (items.length > 0 && !selectedTicketId) {
      setSelectedTicketId(items[0].ticket_id);
    }
  }, [ticketsQuery.data, selectedTicketId]);

  const detailQuery = useQuery({
    queryKey: ["support-ticket-detail", selectedTicketId],
    queryFn: () => getSupportTicketDetail(selectedTicketId!),
    enabled: Boolean(selectedTicketId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      createSupportTicket({
        subject: subject.trim(),
        description: description.trim(),
        category,
        priority,
      }),
    onSuccess: (created) => {
      setActionError(null);
      setSuccessNotice(`Created support ticket ${created.ticket_number}.`);
      setSubject("");
      setDescription("");
      setSelectedTicketId(created.ticket_id);
      void queryClient.invalidateQueries({ queryKey: ["my-support-tickets"] });
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Unable to create ticket.")),
  });

  const replyMutation = useMutation({
    mutationFn: () => replyToSupportTicket(selectedTicketId!, replyBody.trim()),
    onSuccess: () => {
      setActionError(null);
      setReplyBody("");
      void queryClient.invalidateQueries({ queryKey: ["support-ticket-detail", selectedTicketId] });
      void queryClient.invalidateQueries({ queryKey: ["my-support-tickets"] });
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to post reply.")),
  });

  const attachMutation = useMutation({
    mutationFn: (file: File) => uploadTicketAttachment(selectedTicketId!, file),
    onSuccess: () => {
      setActionError(null);
      setSuccessNotice("Attachment uploaded safely to ticket thread.");
      void queryClient.invalidateQueries({ queryKey: ["support-ticket-detail", selectedTicketId] });
    },
    onError: (err) => setActionError(extractApiErrorMessage(err, "Failed to upload attachment.")),
  });

  function handleCreate(e: FormEvent) {
    e.preventDefault();
    setSuccessNotice(null);
    createMutation.mutate();
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900">
          <LifeBuoy className="h-6 w-6 text-indigo-600" />
          Support Center
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Submit technical or account questions, attach supporting files (.pdf/.docx/.txt), and track
          administrator responses.
        </p>
      </div>

      {actionError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {actionError}
        </div>
      )}

      {successNotice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {successNotice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Create New Ticket */}
        <form
          onSubmit={handleCreate}
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <MessageSquarePlus className="h-4 w-4 text-indigo-600" />
            New Support Ticket
          </h2>

          <div>
            <label htmlFor="support-subject" className="block text-xs font-medium text-slate-700">
              Subject
            </label>
            <input
              id="support-subject"
              type="text"
              required
              minLength={4}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Concise summary of your issue"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="support-category" className="block text-xs font-medium text-slate-700">
                Category
              </label>
              <select
                id="support-category"
                value={category}
                onChange={(e) => setCategory(e.target.value as TicketCategory)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="support-priority" className="block text-xs font-medium text-slate-700">
                Priority
              </label>
              <select
                id="support-priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value as TicketPriority)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="support-description" className="block text-xs font-medium text-slate-700">
              Description
            </label>
            <textarea
              id="support-description"
              rows={4}
              required
              minLength={10}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe steps, error codes, or questions..."
              className="mt-1 w-full rounded-lg border border-slate-300 p-2.5 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={createMutation.isPending}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {createMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
            Submit Ticket
          </button>
        </form>

        {/* Ticket List + Thread */}
        <div className="space-y-4 lg:col-span-2">
          {ticketsQuery.isLoading ? (
            <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Loading your support tickets...
            </div>
          ) : (ticketsQuery.data?.items ?? []).length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              You have not opened any support tickets yet.
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                {(ticketsQuery.data?.items ?? []).map((t) => (
                  <button
                    key={t.ticket_id}
                    type="button"
                    onClick={() => setSelectedTicketId(t.ticket_id)}
                    className={`w-full rounded-xl border bg-white p-3.5 text-left shadow-sm transition ${
                      selectedTicketId === t.ticket_id
                        ? "border-indigo-500 ring-1 ring-indigo-500"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-indigo-700">{t.ticket_number}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                        {t.status}
                      </span>
                    </div>
                    <div className="mt-1 font-medium text-slate-900">{t.subject}</div>
                    <div className="mt-1 text-[11px] text-slate-500">
                      {t.category} · {t.priority} · {new Date(t.updated_at).toLocaleDateString()}
                    </div>
                  </button>
                ))}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                {detailQuery.isLoading ? (
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                    Loading conversation...
                  </div>
                ) : detailQuery.data ? (
                  <div className="space-y-3">
                    <div className="border-b border-slate-200 pb-2">
                      <div className="text-xs font-semibold text-indigo-700">
                        {detailQuery.data.ticket_number} · {detailQuery.data.status}
                      </div>
                      <h3 className="font-semibold text-slate-900">{detailQuery.data.subject}</h3>
                    </div>

                    <div className="max-h-64 space-y-2 overflow-y-auto pr-1">
                      {detailQuery.data.messages.map((m) => (
                        <div
                          key={m.message_id}
                          className={`rounded-lg border p-2.5 text-xs ${
                            m.sender_role === "admin"
                              ? "border-indigo-200 bg-indigo-50/50"
                              : "border-slate-200 bg-slate-50"
                          }`}
                        >
                          <div className="flex justify-between font-semibold text-slate-700">
                            <span>
                              {m.sender_name ?? m.sender_role} ({m.sender_role})
                            </span>
                            <span className="font-normal text-slate-400">
                              {new Date(m.created_at).toLocaleString()}
                            </span>
                          </div>
                          <p className="mt-1 whitespace-pre-wrap text-slate-800">{m.body}</p>
                          {m.attachment_file_name && (
                            <div className="mt-1 text-[11px] font-medium text-indigo-700">
                              Attachment: {m.attachment_file_name}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>

                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!replyBody.trim()) return;
                        replyMutation.mutate();
                      }}
                      className="space-y-2 border-t border-slate-200 pt-2.5"
                    >
                      <textarea
                        rows={2}
                        value={replyBody}
                        onChange={(e) => setReplyBody(e.target.value)}
                        placeholder="Write a reply..."
                        className="w-full rounded-lg border border-slate-300 p-2 text-xs focus:border-indigo-500 focus:outline-none"
                      />
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50">
                          <Paperclip className="h-3.5 w-3.5" />
                          Attach (.pdf/.docx/.txt)
                          <input
                            type="file"
                            className="hidden"
                            accept=".pdf,.docx,.txt"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) attachMutation.mutate(file);
                              e.target.value = "";
                            }}
                          />
                        </label>
                        <button
                          type="submit"
                          disabled={replyMutation.isPending || !replyBody.trim()}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                        >
                          <Send className="h-3.5 w-3.5" />
                          Send Reply
                        </button>
                      </div>
                    </form>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">Select a ticket to view messages.</p>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
