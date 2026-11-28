import { apiClient } from "./client";
import {
  BookmarkItem,
  BookmarkListResponse,
  LearningCategoryListResponse,
  LearningTopicDetail,
  LearningTopicListResponse,
  ProgressStatus,
  TopicLevel,
} from "../types/api";

export async function listLearningTopics(params: {
  q?: string;
  category?: string;
  level?: TopicLevel;
} = {}): Promise<LearningTopicListResponse> {
  const { data } = await apiClient.get<LearningTopicListResponse>("/learning/topics", { params });
  return data;
}

export async function getLearningTopicDetail(slug: string): Promise<LearningTopicDetail> {
  const { data } = await apiClient.get<LearningTopicDetail>(`/learning/topics/${slug}`);
  return data;
}

export async function listLearningCategories(): Promise<LearningCategoryListResponse> {
  const { data } = await apiClient.get<LearningCategoryListResponse>("/learning/categories");
  return data;
}

export async function updateLearningProgress(payload: {
  topic_id?: string;
  slug?: string;
  status: ProgressStatus;
  progress_percent: number;
}): Promise<unknown> {
  const { data } = await apiClient.post("/learning/progress", payload);
  return data;
}

export async function listBookmarks(): Promise<BookmarkListResponse> {
  const { data } = await apiClient.get<BookmarkListResponse>("/learning/bookmarks");
  return data;
}

export async function addBookmark(payload: {
  topic_id?: string;
  slug?: string;
}): Promise<BookmarkItem> {
  const { data } = await apiClient.post<BookmarkItem>("/learning/bookmarks", payload);
  return data;
}

export async function removeBookmark(topicId: string): Promise<void> {
  await apiClient.delete(`/learning/bookmarks/${topicId}`);
}
