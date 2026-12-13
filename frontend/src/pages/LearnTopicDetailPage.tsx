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
import { LearnCategoryVisual } from "../components/MonochromeIllustrations";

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
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {extractApiErrorMessage(detailQuery.error, "Learning topic not found.")}
        </div>
      </div>
    );
  }

  const topic = detailQuery.data;

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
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
                ? "border-[#C9A66B]/40 bg-[#C9A66B]/10 text-[#F5C27A]"
                : "border-[#292929] bg-[#171717] text-[#D4D4D4] hover:bg-[#202020]"
            }`}
          >
            <Bookmark className="h-3.5 w-3.5" fill={topic.is_bookmarked ? "currentColor" : "none"} />
            {topic.is_bookmarked ? "Bookmarked" : "Bookmark"}
          </button>

          {topic.progress_status !== "completed" ? (
            <button
              type="button"
              disabled={progressMutation.isPending}
              onClick={() => progressMutation.mutate({ status: "completed", percent: 100 })}
              className="ipr-btn-primary inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Mark Completed
            </button>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-300">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Completed
            </span>
          )}
        </div>
      </div>

      <article className="space-y-6 rounded-2xl border border-[#292929] bg-[#111111] p-6 sm:p-8">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <LearnCategoryVisual category={topic.category} className="h-8 w-8" />
            <span className="rounded-full border border-[#333333] bg-[#191919] px-2.5 py-0.5 font-medium capitalize text-[#C9A66B]">
              {topic.level}
            </span>
            <span className="rounded-md border border-[#292929] bg-[#191919] px-2.5 py-0.5 text-[#D4D4D4]">
              {topic.category}
            </span>
            <span className="text-[#737373]">{topic.estimated_read_minutes} min read</span>
          </div>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight text-[#F5F5F5]">{topic.title}</h1>
          <p className="mt-2 text-sm text-[#A3A3A3]">{topic.summary}</p>
        </div>

        <div className="flex items-start gap-2 rounded-xl border border-[#292929] bg-[#161616] px-3.5 py-2.5 text-xs text-[#A3A3A3]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
          <span>{topic.educational_disclaimer}</span>
        </div>

        <div className="space-y-5">
          {topic.content_sections.map((sec, idx) => (
            <section key={idx} className="space-y-2">
              <h2 className="text-lg font-semibold text-[#F5F5F5]">{sec.heading}</h2>
              <p className="text-sm leading-relaxed text-[#D4D4D4]">{sec.body}</p>
              {sec.key_points.length > 0 && (
                <ul className="list-disc space-y-1 pl-5 text-sm text-[#D4D4D4]">
                  {sec.key_points.map((pt, pIdx) => (
                    <li key={pIdx}>{pt}</li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>

        {/* Authoritative Citations */}
        <div className="border-t border-[#242424] pt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
            Authoritative References &amp; Guidance
          </h3>
          <div className="mt-2.5 space-y-2">
            {topic.authoritative_sources.map((src, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#242424] bg-[#0D0D0D] p-3 text-xs"
              >
                <div>
                  <div className="font-semibold text-[#F5F5F5]">{src.source_title}</div>
                  <div className="mt-0.5 text-[#737373]">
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
                  className="inline-flex items-center gap-1 font-medium text-[#F5F5F5] hover:text-[#C9A66B]"
                >
                  Official Link <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            ))}
          </div>
        </div>

        {/* Related Topics */}
        {topic.related_topics.length > 0 && (
          <div className="border-t border-[#242424] pt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
              Related Topics
            </h3>
            <div className="mt-2.5 grid gap-3 sm:grid-cols-3">
              {topic.related_topics.map((rel) => (
                <Link
                  key={rel.topic_id}
                  to={`/learn/${rel.slug}`}
                  className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-3 text-xs transition hover:border-[#3A3A3A]"
                >
                  <div className="font-semibold text-[#F5F5F5]">{rel.title}</div>
                  <div className="mt-1 capitalize text-[#737373]">
                    {rel.level} · {rel.estimated_read_minutes} min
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
