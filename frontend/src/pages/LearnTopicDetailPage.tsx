import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Bookmark,
  CheckCircle2,
  ExternalLink,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  addBookmark,
  getLearningTopicDetail,
  removeBookmark,
  updateLearningProgress,
} from "../api/learningApi";

export function LearnTopicDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const queryClient = useQueryClient();

  const detailQuery = useQuery({
    queryKey: ["learning-topic", slug],
    queryFn: () => getLearningTopicDetail(slug!),
    enabled: Boolean(slug),
  });

  const progressMutation = useMutation({
    mutationFn: ({ status, percent }: { status: "in_progress" | "completed"; percent: number }) =>
      updateLearningProgress({ slug, status, progress_percent: percent }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning-topic", slug] });
      void queryClient.invalidateQueries({ queryKey: ["learning-topics"] });
    },
  });

  const bookmarkMutation = useMutation({
    mutationFn: async () => {
      const topic = detailQuery.data;
      if (!topic) return;
      if (topic.is_bookmarked) {
        await removeBookmark(topic.topic_id);
      } else {
        await addBookmark({ topic_id: topic.topic_id });
      }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning-topic", slug] });
      void queryClient.invalidateQueries({ queryKey: ["learning-topics"] });
    },
  });

  // Record topic view automatically as in_progress if not yet started
  useEffect(() => {
    const t = detailQuery.data;
    if (t && t.progress_status === "not_started" && !progressMutation.isPending) {
      progressMutation.mutate({ status: "in_progress", percent: 35 });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detailQuery.data?.topic_id]);

  if (detailQuery.isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-16 text-sm text-[#A3A3A3]">
        <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
        Loading educational guide...
      </div>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {extractApiErrorMessage(detailQuery.error, "Learning topic not found.")}
        </div>
      </div>
    );
  }

  const topic = detailQuery.data;

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 lg:px-10">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/learn"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#A3A3A3] transition hover:text-[#F5F5F5]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Learn IPR
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={bookmarkMutation.isPending}
            onClick={() => bookmarkMutation.mutate()}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
              topic.is_bookmarked
                ? "border-[#BBA47A]/40 bg-[#BBA47A]/10 text-[#D2C5AE]"
                : "border-[#292929] bg-[#171717] text-[#D4D4D4] hover:bg-[#202020]"
            }`}
          >
            <Bookmark
              className="h-3.5 w-3.5"
              fill={topic.is_bookmarked ? "currentColor" : "none"}
            />
            {topic.is_bookmarked ? "Bookmarked" : "Bookmark"}
          </button>

          {topic.progress_status !== "completed" ? (
            <button
              type="button"
              disabled={progressMutation.isPending}
              onClick={() => progressMutation.mutate({ status: "completed", percent: 100 })}
              className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Mark Completed
            </button>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Completed
            </span>
          )}
        </div>
      </div>

      {/* Crisp White Editorial Document Reading Sheet */}
      <article className="document-preview space-y-6 rounded-2xl p-6 sm:p-10">
        <div className="border-b border-[#E5E5E5] pb-5">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full border border-[#E5E5E5] bg-[#F5F5F5] px-2.5 py-0.5 font-semibold capitalize text-[#171717]">
              {topic.level}
            </span>
            <span className="rounded-md border border-[#E5E5E5] bg-[#FAFAFA] px-2.5 py-0.5 text-[#404040]">
              {topic.category}
            </span>
            <span className="text-[#525252]">{topic.estimated_read_minutes} min read</span>
          </div>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight text-[#111111] sm:text-3xl">
            {topic.title}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[#404040]">{topic.summary}</p>
        </div>

        <div className="flex items-start gap-2 rounded-xl border border-[#E5E5E5] bg-[#FAFAFA] px-4 py-3 text-xs text-[#404040]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#8F774B]" />
          <span>{topic.educational_disclaimer}</span>
        </div>

        <div className="space-y-6">
          {topic.content_sections.map((sec, idx) => (
            <section key={idx} className="space-y-2">
              <h2 className="text-lg font-semibold text-[#111111]">{sec.heading}</h2>
              <p className="text-sm leading-relaxed text-[#262626]">{sec.body}</p>
              {sec.key_points.length > 0 && (
                <ul className="list-disc space-y-1.5 pl-5 text-sm text-[#262626]">
                  {sec.key_points.map((pt, pIdx) => (
                    <li key={pIdx}>{pt}</li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>

        {/* Authoritative Citations */}
        <div className="border-t border-[#E5E5E5] pt-6">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#525252]">
            Authoritative References &amp; Guidance
          </h3>
          <div className="mt-3 space-y-2.5">
            {topic.authoritative_sources.map((src, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E5E5E5] bg-[#FAFAFA] p-3.5 text-xs"
              >
                <div>
                  <div className="font-semibold text-[#111111]">{src.source_title}</div>
                  <div className="mt-0.5 text-[#525252]">
                    {src.verification_status === "official_guidance"
                      ? "Official Authority Reference"
                      : "Introductory Educational Guidance (Verify latest official rules)"}
                    {src.last_reviewed ? ` · Last reviewed: ${src.last_reviewed}` : ""}
                  </div>
                </div>
                <a
                  href={src.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-[#111111] underline decoration-[#BBA47A] hover:text-black"
                >
                  Official Link <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            ))}
          </div>
        </div>

        {/* Related Topics */}
        {topic.related_topics.length > 0 && (
          <div className="border-t border-[#E5E5E5] pt-6">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#525252]">
              Related Topics
            </h3>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              {topic.related_topics.map((rel) => (
                <Link
                  key={rel.topic_id}
                  to={`/learn/${rel.slug}`}
                  className="rounded-xl border border-[#E5E5E5] bg-[#FAFAFA] p-3 text-xs transition hover:border-[#BDBDBD] hover:bg-[#F5F5F5]"
                >
                  <div className="font-semibold text-[#111111]">{rel.title}</div>
                  <div className="mt-1 capitalize text-[#525252]">
                    {rel.level} &middot; {rel.estimated_read_minutes} min
                  </div>
                </Link>
              ))}
            </div>
          </div>
        )}
      </article>
    </div>
  );
}
