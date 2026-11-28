import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bookmark,
  BookOpen,
  CheckCircle2,
  Clock,
  Loader2,
  Search,
  ShieldAlert,
} from "lucide-react";
import { extractApiErrorMessage } from "../api/client";
import {
  addBookmark,
  listLearningCategories,
  listLearningTopics,
  removeBookmark,
} from "../api/learningApi";
import { LearningTopicSummary, TopicLevel } from "../types/api";

function levelBadge(level: TopicLevel): string {
  if (level === "beginner") return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (level === "intermediate") return "bg-sky-50 text-sky-700 border-sky-200";
  return "bg-indigo-50 text-indigo-700 border-indigo-200";
}

export function LearnIprPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [selectedLevel, setSelectedLevel] = useState<"" | TopicLevel>("");
  const [showBookmarkedOnly, setShowBookmarkedOnly] = useState(false);

  const topicsQuery = useQuery({
    queryKey: ["learning-topics", search, selectedCategory, selectedLevel],
    queryFn: () =>
      listLearningTopics({
        q: search || undefined,
        category: selectedCategory || undefined,
        level: selectedLevel || undefined,
      }),
  });

  const categoriesQuery = useQuery({
    queryKey: ["learning-categories"],
    queryFn: listLearningCategories,
  });

  const toggleBookmarkMutation = useMutation({
    mutationFn: async (topic: LearningTopicSummary) => {
      if (topic.is_bookmarked) {
        await removeBookmark(topic.topic_id);
      } else {
        await addBookmark({ topic_id: topic.topic_id });
      }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["learning-topics"] });
    },
  });

  const data = topicsQuery.data;
  const visibleItems = (data?.items ?? []).filter((t) =>
    showBookmarkedOnly ? t.is_bookmarked : true
  );
  const overallPct =
    data && data.total_topics > 0
      ? Math.round((data.completed_count / data.total_topics) * 100)
      : 0;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold tracking-tight text-[#171526]">
            <BookOpen className="h-6 w-6 text-[#7775E8]" />
            Learn IPR — Educational Research Center
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Structured guides on intellectual property fundamentals, prior-art search, and invention
            documentation referencing IP India (CGPDTM) and WIPO resources.
          </p>
        </div>
      </div>

      {/* Mandatory Educational Disclaimer */}
      <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50/80 px-4 py-3 text-xs text-amber-900 backdrop-blur-md">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <span>
          <strong>Educational Content Only (Not Legal Advice):</strong> Guides summarize introductory
          IPR concepts with official reference links. Consult IP India, WIPO, or a registered patent
          professional for formal legal interpretation.
        </span>
      </div>

      {/* Progress & Bookmarks KPI Bar */}
      {data && (
        <div className="grid gap-4 sm:grid-cols-4">
          <div className="ipr-glass-card rounded-2xl p-4 sm:col-span-2">
            <div className="flex items-center justify-between text-xs font-medium text-slate-600">
              <span>Your Reading Completion</span>
              <span>
                {data.completed_count} / {data.total_topics} topics ({overallPct}%)
              </span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-indigo-600 transition-all"
                style={{ width: `${overallPct}%` }}
              />
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">In Progress</div>
            <div className="mt-1 text-xl font-bold text-slate-900">{data.in_progress_count}</div>
          </div>

          <button
            type="button"
            onClick={() => setShowBookmarkedOnly((prev) => !prev)}
            className={`rounded-xl border p-4 text-left shadow-sm transition ${
              showBookmarkedOnly
                ? "border-indigo-500 bg-indigo-50"
                : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Saved Bookmarks</span>
              <Bookmark className="h-4 w-4 text-indigo-600" />
            </div>
            <div className="mt-1 text-xl font-bold text-slate-900">
              {data.bookmarked_count}{" "}
              <span className="text-xs font-normal text-indigo-700">
                {showBookmarkedOnly ? "(Filtered)" : "(Click to filter)"}
              </span>
            </div>
          </button>
        </div>
      )}

      {/* Recently Viewed */}
      {data && data.recently_viewed.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Recently Viewed Topics
          </h2>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {data.recently_viewed.map((rv) => (
              <Link
                key={rv.topic_id}
                to={`/learn/${rv.slug}`}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-800 hover:border-indigo-300 hover:bg-indigo-50/40"
              >
                {rv.progress_status === "completed" ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                ) : (
                  <Clock className="h-3.5 w-3.5 text-indigo-600" />
                )}
                {rv.title}
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search IPR topics, patents, prior-art guides..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Categories</option>
          {(categoriesQuery.data?.items ?? []).map((c) => (
            <option key={c.category} value={c.category}>
              {c.category} ({c.topic_count})
            </option>
          ))}
        </select>

        <select
          value={selectedLevel}
          onChange={(e) => setSelectedLevel(e.target.value as "" | TopicLevel)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Levels</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
      </div>

      {/* Loading / Error / Empty */}
      {topicsQuery.isLoading && (
        <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-600" />
          Loading educational topics...
        </div>
      )}

      {topicsQuery.isError && (
        <div role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {extractApiErrorMessage(topicsQuery.error, "Unable to load Learn IPR topics.")}
        </div>
      )}

      {!topicsQuery.isLoading && visibleItems.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
          No learning topics match your current search or filter selection.
        </div>
      )}

      {/* Topic Cards Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {visibleItems.map((topic) => (
          <article
            key={topic.topic_id}
            className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-200"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${levelBadge(
                      topic.level
                    )}`}
                  >
                    {topic.level}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                    {topic.category}
                  </span>
                </div>
                <button
                  type="button"
                  aria-label={topic.is_bookmarked ? "Remove bookmark" : "Bookmark topic"}
                  onClick={() => toggleBookmarkMutation.mutate(topic)}
                  className={`rounded p-1 transition ${
                    topic.is_bookmarked
                      ? "text-indigo-600 hover:bg-indigo-50"
                      : "text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                  }`}
                >
                  <Bookmark
                    className="h-4 w-4"
                    fill={topic.is_bookmarked ? "currentColor" : "none"}
                  />
                </button>
              </div>

              <Link to={`/learn/${topic.slug}`} className="mt-3 block group">
                <h3 className="text-base font-semibold text-slate-900 group-hover:text-indigo-600">
                  {topic.title}
                </h3>
                <p className="mt-1.5 text-sm text-slate-600 line-clamp-3">{topic.summary}</p>
              </Link>
            </div>

            <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
              <span>{topic.estimated_read_minutes} min read</span>
              <span
                className={`font-medium capitalize ${
                  topic.progress_status === "completed"
                    ? "text-emerald-700"
                    : topic.progress_status === "in_progress"
                    ? "text-indigo-700"
                    : "text-slate-400"
                }`}
              >
                {topic.progress_status.replace(/_/g, " ")}
              </span>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
