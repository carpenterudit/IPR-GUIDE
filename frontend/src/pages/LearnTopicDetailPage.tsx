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
      <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
        Loading educational guide...
      </div>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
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
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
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
                ? "border-indigo-300 bg-indigo-50 text-indigo-800"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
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
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Mark Completed
            </button>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Completed
            </span>
          )}
        </div>
      </div>

      <article className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 font-medium capitalize text-indigo-700">
              {topic.level}
            </span>
            <span className="rounded bg-slate-100 px-2.5 py-0.5 text-slate-700">
              {topic.category}
            </span>
            <span className="text-slate-500">{topic.estimated_read_minutes} min read</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">{topic.title}</h1>
          <p className="mt-2 text-sm text-slate-600">{topic.summary}</p>
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>{topic.educational_disclaimer}</span>
        </div>

        <div className="space-y-5">
          {topic.content_sections.map((sec, idx) => (
            <section key={idx} className="space-y-2">
              <h2 className="text-lg font-semibold text-slate-900">{sec.heading}</h2>
              <p className="text-sm leading-relaxed text-slate-700">{sec.body}</p>
              {sec.key_points.length > 0 && (
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {sec.key_points.map((pt, pIdx) => (
                    <li key={pIdx}>{pt}</li>
                  ))}
                </ul>
              )}
            </section>
          ))}
        </div>

        {/* Authoritative Citations */}
        <div className="border-t border-slate-200 pt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Authoritative References &amp; Guidance
          </h3>
          <div className="mt-2.5 space-y-2">
            {topic.authoritative_sources.map((src, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
              >
                <div>
                  <div className="font-semibold text-slate-800">{src.source_title}</div>
                  <div className="mt-0.5 text-slate-500">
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
                  className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline"
                >
                  Official Link <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            ))}
          </div>
        </div>

        {/* Related Topics */}
        {topic.related_topics.length > 0 && (
          <div className="border-t border-slate-200 pt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Related Topics
            </h3>
            <div className="mt-2.5 grid gap-3 sm:grid-cols-3">
              {topic.related_topics.map((rel) => (
                <Link
                  key={rel.topic_id}
                  to={`/learn/${rel.slug}`}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs hover:border-indigo-300"
                >
                  <div className="font-semibold text-slate-900">{rel.title}</div>
                  <div className="mt-1 capitalize text-slate-500">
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
