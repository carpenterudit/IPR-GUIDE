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
import { LearnCategoryVisual } from "../components/MonochromeIllustrations";

function levelBadge(level: TopicLevel): string {
  if (level === "beginner") return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
  if (level === "intermediate") return "border-[#C9A66B]/30 bg-[#C9A66B]/10 text-[#F5C27A]";
  return "border-[#333333] bg-[#191919] text-[#D4D4D4]";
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
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-[#F5F5F5]">
            <BookOpen className="h-6 w-6 text-[#C9A66B]" />
            Learn IPR — Educational Research Center
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Structured guides on intellectual property fundamentals, prior-art search, and invention
            documentation referencing IP India (CGPDTM) and WIPO resources.
          </p>
        </div>
      </div>

      {/* Mandatory Educational Disclaimer */}
      <div className="flex items-start gap-2 rounded-2xl border border-[#292929] bg-[#111111] px-4 py-3 text-xs text-[#A3A3A3]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#C9A66B]" />
        <span>
          <strong>Educational Content Only (Not Legal Advice):</strong> Guides summarize introductory
          IPR concepts with official reference links. Consult IP India, WIPO, or a registered patent
          professional for formal legal interpretation.
        </span>
      </div>

      {/* Progress & Bookmarks KPI Bar */}
      {data && (
        <div className="grid gap-4 sm:grid-cols-4">
          <div className="rounded-2xl border border-[#292929] bg-[#111111] p-4 sm:col-span-2">
            <div className="flex items-center justify-between text-xs font-medium text-[#A3A3A3]">
              <span>Your Reading Completion</span>
              <span className="text-[#F5F5F5]">
                {data.completed_count} / {data.total_topics} topics ({overallPct}%)
              </span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#1C1C1C]">
              <div
                className="h-full rounded-full bg-[#F5F5F5] transition-all"
                style={{ width: `${overallPct}%` }}
              />
            </div>
          </div>

          <div className="rounded-2xl border border-[#292929] bg-[#111111] p-4">
            <div className="text-xs font-medium text-[#737373]">In Progress</div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">{data.in_progress_count}</div>
          </div>

          <button
            type="button"
            onClick={() => setShowBookmarkedOnly((prev) => !prev)}
            className={`rounded-2xl border p-4 text-left transition ${
              showBookmarkedOnly
                ? "border-[#525252] bg-[#1A1A1A]"
                : "border-[#292929] bg-[#111111] hover:border-[#3A3A3A]"
            }`}
          >
            <div className="flex items-center justify-between text-xs font-medium text-[#A3A3A3]">
              <span>Saved Bookmarks</span>
              <Bookmark className="h-4 w-4 text-[#C9A66B]" />
            </div>
            <div className="mt-1 text-xl font-bold text-[#F5F5F5]">
              {data.bookmarked_count}{" "}
              <span className="text-xs font-normal text-[#A3A3A3]">
                {showBookmarkedOnly ? "(Filtered)" : "(Click to filter)"}
              </span>
            </div>
          </button>
        </div>
      )}

      {/* Recently Viewed */}
      {data && data.recently_viewed.length > 0 && (
        <div className="rounded-2xl border border-[#292929] bg-[#111111] p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide text-[#737373]">
            Recently Viewed Topics
          </h2>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {data.recently_viewed.map((rv) => (
              <Link
                key={rv.topic_id}
                to={`/learn/${rv.slug}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#292929] bg-[#171717] px-3 py-1.5 text-xs font-medium text-[#D4D4D4] hover:border-[#3A3A3A] hover:bg-[#202020] hover:text-[#F5F5F5]"
              >
                {rv.progress_status === "completed" ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                ) : (
                  <Clock className="h-3.5 w-3.5 text-[#C9A66B]" />
                )}
                {rv.title}
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-wrap gap-3 rounded-2xl border border-[#292929] bg-[#111111] p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-[#737373]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search IPR topics, patents, prior-art guides..."
            className="w-full rounded-xl border border-[#292929] bg-[#191919] py-2 pl-9 pr-3 text-sm text-[#F5F5F5] placeholder-[#737373] focus:border-[#525252] focus:outline-none"
          />
        </div>

        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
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
          className="rounded-xl border border-[#292929] bg-[#191919] px-3 py-2 text-sm text-[#F5F5F5] focus:border-[#525252] focus:outline-none"
        >
          <option value="">All Levels</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
      </div>

      {/* Loading / Error / Empty */}
      {topicsQuery.isLoading && (
        <div className="flex items-center gap-2 py-8 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Loading educational topics...
        </div>
      )}

      {topicsQuery.isError && (
        <div role="alert" className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          {extractApiErrorMessage(topicsQuery.error, "Unable to load Learn IPR topics.")}
        </div>
      )}

      {!topicsQuery.isLoading && visibleItems.length === 0 && (
        <div className="rounded-2xl border border-dashed border-[#2E2E2E] bg-[#111111] p-8 text-center text-sm text-[#A3A3A3]">
          No learning topics match your current search or filter selection.
        </div>
      )}

      {/* Topic Cards Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {visibleItems.map((topic) => (
          <article
            key={topic.topic_id}
            className="flex flex-col justify-between rounded-2xl border border-[#292929] bg-[#111111] p-5 transition hover:border-[#3A3A3A]"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <LearnCategoryVisual category={topic.category} className="h-8 w-8 shrink-0" />
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${levelBadge(
                      topic.level
                    )}`}
                  >
                    {topic.level}
                  </span>
                  <span className="rounded-md border border-[#292929] bg-[#191919] px-2 py-0.5 text-[11px] text-[#D4D4D4]">
                    {topic.category}
                  </span>
                </div>
                <button
                  type="button"
                  aria-label={topic.is_bookmarked ? "Remove bookmark" : "Bookmark topic"}
                  onClick={() => toggleBookmarkMutation.mutate(topic)}
                  className={`rounded p-1 transition ${
                    topic.is_bookmarked
                      ? "text-[#C9A66B] hover:bg-[#191919]"
                      : "text-[#737373] hover:bg-[#191919] hover:text-[#D4D4D4]"
                  }`}
                >
                  <Bookmark
                    className="h-4 w-4"
                    fill={topic.is_bookmarked ? "currentColor" : "none"}
                  />
                </button>
              </div>

              <Link to={`/learn/${topic.slug}`} className="mt-3 block group">
                <h3 className="text-base font-semibold text-[#F5F5F5] group-hover:text-white">
                  {topic.title}
                </h3>
                <p className="mt-1.5 text-sm text-[#A3A3A3] line-clamp-3">{topic.summary}</p>
              </Link>
            </div>

            <div className="mt-4 flex items-center justify-between border-t border-[#242424] pt-3 text-xs text-[#737373]">
              <span>{topic.estimated_read_minutes} min read</span>
              <span
                className={`font-medium capitalize ${
                  topic.progress_status === "completed"
                    ? "text-emerald-400"
                    : topic.progress_status === "in_progress"
                    ? "text-[#C9A66B]"
                    : "text-[#737373]"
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
