import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Bookmark,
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
import { ResearchHero } from "../components/ResearchHero";
import { LearningTopicSummary, TopicLevel } from "../types/api";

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
  const categories = categoriesQuery.data?.items ?? [];
  const firstTopic = visibleItems[0] ?? data?.items?.[0] ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-7 px-4 py-8 sm:px-6 lg:px-10">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            A field guide to IP
          </p>
          <h1 className="mt-1.5 text-3xl font-semibold tracking-tight text-[#F5F5F5] sm:text-[34px]">
            Learn IPR
          </h1>
          <p className="mt-1 text-sm text-[#A3A3A3]">
            Clear, practical introductions to intellectual property research referencing IP India
            and WIPO guidance.
          </p>
        </div>

        {data && (
          <button
            type="button"
            onClick={() => setShowBookmarkedOnly((prev) => !prev)}
            className={`inline-flex shrink-0 items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
              showBookmarkedOnly
                ? "border-[#BBA47A] bg-[#202020] text-[#F5F5F5]"
                : "border-[#242424] bg-[#121212] text-[#D4D4D4] hover:border-[#404040] hover:text-[#F5F5F5]"
            }`}
          >
            <Bookmark
              className="h-3.5 w-3.5 text-[#BBA47A]"
              fill={showBookmarkedOnly ? "currentColor" : "none"}
            />
            <span>Your reading list</span>
            <span className="rounded bg-[#202020] px-1.5 py-0.5 font-mono text-[11px] text-[#F5F5F5]">
              {data.bookmarked_count}
            </span>
          </button>
        )}
      </div>

      {/* Researcher's Desk Editorial Hero */}
      <ResearchHero
        eyebrow="THE RESEARCHER'S DESK"
        title="Start with the"
        italicTitle="shape of a patent."
        description="Learn how claims, drawings, and descriptions work together in a patent document."
        actionLabel={firstTopic ? "Read the guide" : undefined}
        actionTo={firstTopic ? `/learn/${firstTopic.slug}` : undefined}
        imageSrc="/images/ipr/learn-ipr-patent-documents.webp"
        imageAlt="Open technical patent specification book with brass magnifying glass and black fountain pen on dark table"
      />

      {/* Category Pills & Search / Level Controls */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setSelectedCategory("")}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-all duration-150 active:scale-[0.97] ${
                selectedCategory === ""
                  ? "border-[#404040] bg-[#202020] text-[#F5F5F5]"
                  : "border-[#242424] bg-[#121212] text-[#858585] hover:-translate-y-0.5 hover:border-[#333333] hover:text-[#E5E5E5]"
              }`}
            >
              All topics
            </button>
            {categories.map((c) => (
              <button
                key={c.category}
                type="button"
                onClick={() => setSelectedCategory(c.category)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition-all duration-150 active:scale-[0.97] ${
                  selectedCategory === c.category
                    ? "border-[#404040] bg-[#202020] text-[#F5F5F5]"
                    : "border-[#242424] bg-[#121212] text-[#858585] hover:-translate-y-0.5 hover:border-[#333333] hover:text-[#E5E5E5]"
                }`}
              >
                {c.category}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[210px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#737373]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search IPR topics, patents, prior-art guides..."
                className="w-full rounded-lg border border-[#242424] bg-[#121212] py-1.5 pl-8 pr-3 text-xs text-[#F5F5F5] placeholder-[#737373] transition focus:border-[#404040] focus:outline-none"
              />
            </div>

            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="rounded-lg border border-[#242424] bg-[#121212] px-2.5 py-1.5 text-xs text-[#D4D4D4] focus:border-[#404040] focus:outline-none"
            >
              <option value="">All Categories</option>
              {categories.map((c) => (
                <option key={c.category} value={c.category}>
                  {c.category} ({c.topic_count})
                </option>
              ))}
            </select>

            <select
              value={selectedLevel}
              onChange={(e) => setSelectedLevel(e.target.value as "" | TopicLevel)}
              className="rounded-lg border border-[#242424] bg-[#121212] px-2.5 py-1.5 text-xs text-[#D4D4D4] focus:border-[#404040] focus:outline-none"
            >
              <option value="">All Levels</option>
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
        </div>

        {/* Mandatory Educational Disclaimer */}
        <div className="flex items-start gap-2 rounded-[10px] border border-[#202020] bg-[#121212] px-4 py-2.5 text-xs text-[#858585]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#BBA47A]" />
          <span>
            <strong className="text-[#D4D4D4]">Educational Content Only (Not Legal Advice):</strong>{" "}
            Guides summarize introductory IPR concepts with official reference links. Consult IP
            India, WIPO, or a registered patent professional for formal legal interpretation.
          </span>
        </div>

        {data && data.recently_viewed.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#737373]">
            <span>Recently viewed:</span>
            {data.recently_viewed.map((rv) => (
              <Link
                key={rv.topic_id}
                to={`/learn/${rv.slug}`}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#242424] bg-[#121212] px-2.5 py-1 text-xs text-[#D4D4D4] transition hover:border-[#404040] hover:text-[#F5F5F5]"
              >
                {rv.progress_status === "completed" ? (
                  <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                ) : (
                  <Clock className="h-3 w-3 text-[#BBA47A]" />
                )}
                {rv.title}
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Loading / Error / Empty */}
      {topicsQuery.isLoading && (
        <div className="flex items-center gap-2 py-8 text-sm text-[#A3A3A3]">
          <Loader2 className="h-5 w-5 animate-spin text-[#F5F5F5]" />
          Loading educational topics...
        </div>
      )}

      {topicsQuery.isError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-200"
        >
          {extractApiErrorMessage(topicsQuery.error, "Unable to load Learn IPR topics.")}
        </div>
      )}

      {!topicsQuery.isLoading && visibleItems.length === 0 && (
        <div className="rounded-[14px] border border-dashed border-[#292929] bg-[#121212] p-10 text-center text-sm text-[#858585]">
          No learning topics match your current search or filter selection.
        </div>
      )}

      {/* 2-Column Editorial Topic Cards */}
      <div className="grid gap-4 md:grid-cols-2">
        {visibleItems.map((topic, idx) => (
          <article
            key={topic.topic_id}
            className="ipr-card-interactive group flex flex-col justify-between rounded-[14px] border border-[#242424] bg-[#121212] p-6"
          >
            <div>
              <div className="flex items-center justify-between gap-2 text-xs text-[#737373]">
                <span>{topic.category}</span>
                <div className="flex items-center gap-3">
                  <span>{topic.estimated_read_minutes} min</span>
                  <button
                    type="button"
                    aria-label={topic.is_bookmarked ? "Remove bookmark" : "Bookmark topic"}
                    onClick={() => toggleBookmarkMutation.mutate(topic)}
                    className={`rounded p-1 transition-all duration-150 hover:scale-110 active:scale-90 ${
                      topic.is_bookmarked
                        ? "text-[#BBA47A] hover:bg-[#202020]"
                        : "text-[#737373] hover:bg-[#202020] hover:text-[#D4D4D4]"
                    }`}
                  >
                    <Bookmark
                      className="h-3.5 w-3.5"
                      fill={topic.is_bookmarked ? "currentColor" : "none"}
                    />
                  </button>
                </div>
              </div>

              <div className="mt-3 font-mono text-[11px] text-[#737373]">
                {String(idx + 1).padStart(2, "0")}
              </div>

              <Link to={`/learn/${topic.slug}`} className="mt-1.5 block">
                <h2 className="text-[17px] font-semibold leading-snug text-[#F5F5F5] transition group-hover:text-white">
                  {topic.title}
                </h2>
                <p className="mt-2 line-clamp-2 text-[13px] leading-relaxed text-[#858585]">
                  {topic.summary}
                </p>
              </Link>
            </div>

            <div className="mt-6 flex items-center justify-between border-t border-[#202020] pt-4 text-xs">
              <Link
                to={`/learn/${topic.slug}`}
                className="inline-flex items-center gap-1.5 font-medium text-[#E5E5E5] transition-colors duration-150 hover:text-[#BBA47A]"
              >
                Open overview
                <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
              <span className="capitalize text-[#737373]">
                {topic.level} &middot; {topic.progress_status.replace(/_/g, " ")}
              </span>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
