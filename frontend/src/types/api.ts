export type UserRole = "user" | "admin";
export type UserCategory = "inventor" | "student" | "researcher" | "startup";
export type InventionStatus = "draft" | "submitted" | "archived";
export type ExtractionStatus = "pending" | "processing" | "completed" | "failed";

export interface UserPublic {
  user_id: string;
  name: string;
  email: string;
  role: UserRole;
  user_category: string;
  organization?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in_seconds: number;
  user: UserPublic;
}

export interface MessageResponse {
  message: string;
}

export interface InventorInfo {
  primary_inventor?: string | null;
  co_inventors: string[];
  contact_email?: string | null;
  affiliation?: string | null;
}

export interface DocumentMetadata {
  document_id: string;
  invention_id: string;
  file_name: string;
  file_type: "pdf" | "docx" | "txt";
  mime_type: string;
  file_size_bytes: number;
  sha256_checksum: string;
  extraction_status: ExtractionStatus;
  extraction_method?: string | null;
  page_count?: number | null;
  extracted_text?: string | null;
  extraction_error?: string | null;
  uploaded_at: string;
}

export interface DocumentListResponse {
  items: DocumentMetadata[];
  total: number;
}

export interface Invention {
  invention_id: string;
  user_id: string;
  title: string;
  technical_field?: string | null;
  problem_statement?: string | null;
  proposed_solution?: string | null;
  description?: string | null;
  key_features?: string[] | null;
  advantages?: string | null;
  existing_technology?: string | null;
  keywords?: string[] | null;
  inventor_info?: InventorInfo | null;
  status: InventionStatus;
  extracted_combined_text?: string | null;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
  documents: DocumentMetadata[];
}

export interface InventionSummary {
  invention_id: string;
  user_id: string;
  title: string;
  technical_field?: string | null;
  status: InventionStatus;
  keywords?: string[] | null;
  document_count: number;
  created_at: string;
  updated_at: string;
}

export interface InventionListResponse {
  items: InventionSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface InventionPayload {
  title: string;
  technical_field?: string | null;
  problem_statement?: string | null;
  proposed_solution?: string | null;
  description?: string | null;
  key_features?: string[] | null;
  advantages?: string | null;
  existing_technology?: string | null;
  keywords?: string[] | null;
  inventor_info?: InventorInfo | null;
  status?: InventionStatus;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}

export type ExtractionMethod = "ai" | "deterministic";

export interface ExtractedFeature {
  feature_id: string;
  analysis_id: string;
  feature_code: string;
  feature_name: string;
  description: string;
  feature_category: string;
  evidence_text?: string | null;
  source_reference?: string | null;
  confidence_score: number;
  extraction_method: ExtractionMethod;
  importance: string;
  created_at: string;
}

export interface ComponentFunction {
  component_name: string;
  function: string;
  source_reference?: string | null;
}

export interface ComponentRelationship {
  source_component: string;
  target_component: string;
  relationship: string;
}

export interface StructuredExtraction {
  invention_title: string;
  technical_field: string;
  summary: string;
  technical_problem: string;
  proposed_solution: string;
  components_and_functions: ComponentFunction[];
  working_mechanism: string;
  technical_advantages: string[];
  technical_keywords: string[];
  possible_applications: string[];
  component_relationships: ComponentRelationship[];
  missing_or_unclear_info: string[];
}

export interface AnalysisDetail {
  analysis_id: string;
  invention_id: string;
  status: "pending" | "processing" | "completed" | "failed" | string;
  current_stage: string;
  progress_percent: number;
  extraction_method?: ExtractionMethod | null;
  is_fallback: boolean;
  llm_provider_used?: string | null;
  ai_summary?: string | null;
  structured_extraction?: StructuredExtraction | null;
  search_keywords?: string[] | null;
  completeness_score?: number | null;
  warnings: string[];
  error_message?: string | null;
  duplicate_reused: boolean;
  legal_disclaimer: string;
  extracted_features: ExtractedFeature[];
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface AnalysisSummary {
  analysis_id: string;
  invention_id: string;
  status: string;
  current_stage: string;
  progress_percent: number;
  extraction_method?: ExtractionMethod | null;
  is_fallback: boolean;
  llm_provider_used?: string | null;
  completeness_score?: number | null;
  feature_count: number;
  warnings: string[];
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface AnalysisListResponse {
  invention_id: string;
  items: AnalysisSummary[];
  total: number;
}

export type ProviderKey =
  | "openalex"
  | "crossref"
  | "arxiv"
  | "demo_patent_corpus"
  | "patentsview";

export interface GeneratedQueries {
  query_notice: string;
  primary_query: string;
  exact_phrase_queries: string[];
  keyword_combination_queries: string[];
  synonym_expanded_queries: string[];
  technical_concept_queries: string[];
}

export interface MatchedFeatureRef {
  feature_code: string;
  feature_name: string;
  overlap_terms: string[];
}

export interface ProviderRun {
  run_id: string;
  provider_key: string;
  query_used?: string | null;
  status: string;
  results_count: number;
  error_detail?: string | null;
  duration_ms?: number | null;
}

export interface SourceDocument {
  source_id: string;
  source_provider: string;
  source_type: string;
  external_id?: string | null;
  doi?: string | null;
  publication_number?: string | null;
  title: string;
  abstract?: string | null;
  authors: string[];
  publication_date?: string | null;
  original_url?: string | null;
  is_demo_data: boolean;
  retrieved_at: string;
}

export interface RankedSourceMatch {
  match_id: string;
  rank_order: number;
  relevance_score: number;
  relevance_percent: number;
  relevance_band: "High" | "Moderate" | "Low";
  score_label: string;
  score_explanation: string;
  matched_features: MatchedFeatureRef[];
  matched_keywords: string[];
  source: SourceDocument;
}

export interface SearchRunDetail {
  search_run_id: string;
  invention_id: string;
  analysis_id?: string | null;
  status: string;
  generated_queries: GeneratedQueries;
  total_sources_found: number;
  warnings: string[];
  error_message?: string | null;
  legal_disclaimer: string;
  provider_runs: ProviderRun[];
  results: RankedSourceMatch[];
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface SearchRunSummary {
  search_run_id: string;
  invention_id: string;
  analysis_id?: string | null;
  status: string;
  total_sources_found: number;
  warnings: string[];
  provider_runs: ProviderRun[];
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface SearchRunListResponse {
  invention_id: string;
  items: SearchRunSummary[];
  total: number;
}

export type StandaloneProviderStatusValue =
  | "success"
  | "empty"
  | "failed"
  | "rate_limited"
  | "disabled"
  | "timeout";

export interface StandaloneProviderStatus {
  provider_key: string;
  display_name: string;
  status: StandaloneProviderStatusValue;
  results_count: number;
  error_detail?: string | null;
  duration_ms: number;
}

export interface StandaloneSearchResultItem {
  rank_order: number;
  title: string;
  abstract?: string | null;
  authors: string[];
  publication_date?: string | null;
  doi?: string | null;
  publication_number?: string | null;
  external_id?: string | null;
  source: string;
  source_url?: string | null;
  document_type: string;
  is_demo_data: boolean;
  relevance_score: number;
  relevance_percent: number;
  relevance_band: "High" | "Moderate" | "Low";
  score_label: string;
  score_explanation: string;
  matched_keywords: string[];
  metadata_limitations: string[];
  retrieved_at: string;
}

export interface StandaloneSearchResponse {
  query: string;
  providers_requested: string[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
  has_more: boolean;
  provider_statuses: StandaloneProviderStatus[];
  warnings: string[];
  legal_disclaimer: string;
  results: StandaloneSearchResultItem[];
}

export type SimilarityBand = "High" | "Moderate" | "Low";
export type SeverityLevel = "high" | "medium" | "low";
export type FeatureOverlapStatus =
  | "similar"
  | "partially_overlapping"
  | "different"
  | "insufficient_source_detail";

export interface FeatureComparisonItem {
  feature_code: string;
  feature_name: string;
  similarity_score: number;
  overlap_status: FeatureOverlapStatus;
  explanation: string;
  matched_terms: string[];
  source_evidence?: string | null;
  evidence_reference?: string | null;
}

export interface EvidenceReferenceItem {
  reference_type: "source_document" | "invention_submission";
  title: string;
  provider?: string | null;
  publication_number_or_doi?: string | null;
  url?: string | null;
  excerpt: string;
  verified: boolean;
}

export interface ComparisonSourceSummary {
  source_id: string;
  source_provider: string;
  source_type: string;
  doi?: string | null;
  publication_number?: string | null;
  title: string;
  abstract?: string | null;
  authors: string[];
  publication_date?: string | null;
  original_url?: string | null;
  is_demo_data: boolean;
}

export interface InventionComparisonContext {
  invention_id: string;
  title: string;
  technical_field?: string | null;
  problem_statement?: string | null;
  proposed_solution?: string | null;
  feature_count: number;
}

export interface ComparisonItem {
  comparison_id: string;
  invention_id: string;
  analysis_id?: string | null;
  search_run_id?: string | null;
  source_id: string;
  rank_order: number;
  overall_similarity_score: number;
  model_estimate_percent: number;
  similarity_band: SimilarityBand;
  score_label: string;
  comparison_method: string;
  provider_used?: string | null;
  confidence_indicator: SeverityLevel;
  feature_similarity_score?: number | null;
  problem_solution_score?: number | null;
  keyword_concept_score?: number | null;
  findings: string;
  feature_comparisons: FeatureComparisonItem[];
  differing_features: string[];
  overlapping_concepts: string[];
  further_investigation: string[];
  evidence_excerpts: string[];
  evidence_references: EvidenceReferenceItem[];
  is_ai_generated: boolean;
  source: ComparisonSourceSummary;
  created_at: string;
}

export interface ComparisonDetail extends ComparisonItem {
  invention_context: InventionComparisonContext;
  legal_disclaimer: string;
}

export interface ComparisonListResponse {
  invention_id: string;
  total: number;
  latest_comparison_method?: string | null;
  latest_provider_used?: string | null;
  score_disclaimer: string;
  items: ComparisonItem[];
}

export interface DocumentationGap {
  gap_id: string;
  invention_id: string;
  analysis_id?: string | null;
  category: string;
  gap_title: string;
  description: string;
  severity: SeverityLevel;
  related_feature?: string | null;
  evidence_or_reason?: string | null;
  suggested_clarification_question?: string | null;
  detection_method: ExtractionMethod;
  provider_used?: string | null;
  created_at: string;
}

export interface GapListResponse {
  invention_id: string;
  total: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  legal_disclaimer: string;
  items: DocumentationGap[];
}

export interface RecommendationItem {
  recommendation_id: string;
  invention_id: string;
  analysis_id?: string | null;
  gap_id?: string | null;
  recommendation_type: string;
  title: string;
  description: string;
  priority: SeverityLevel;
  related_feature?: string | null;
  grounded_in_sources: string[];
  detection_method: ExtractionMethod;
  is_ai_generated: boolean;
  provider_used?: string | null;
  created_at: string;
}

export interface RecommendationListResponse {
  invention_id: string;
  total: number;
  legal_disclaimer: string;
  items: RecommendationItem[];
}

export interface CompareRunResponse {
  invention_id: string;
  analysis_id?: string | null;
  search_run_id?: string | null;
  duplicate_reused: boolean;
  comparison_method: string;
  provider_used?: string | null;
  is_fallback: boolean;
  warnings: string[];
  score_disclaimer: string;
  legal_disclaimer: string;
  comparisons: ComparisonItem[];
  gaps: DocumentationGap[];
  recommendations: RecommendationItem[];
}

export interface CompareRequest {
  force_rerun?: boolean;
  use_embeddings?: boolean;
  use_gemini?: boolean;
  max_sources?: number;
}

export interface ReportSectionAvailability {
  invention_details: boolean;
  documents_count: number;
  ai_feature_analysis: boolean;
  prior_art_discovery: boolean;
  similarity_comparison: boolean;
  technical_gaps: boolean;
  recommendations: boolean;
}

export interface ReportPreviewKeyValue {
  label: string;
  value: string;
}

export interface ReportPreviewTable {
  columns: string[];
  rows: string[][];
}

export interface ReportPreviewSection {
  key: string;
  code: string;
  title: string;
  available: boolean;
  summary?: string | null;
  paragraphs: string[];
  key_values: ReportPreviewKeyValue[];
  bullets: string[];
  table?: ReportPreviewTable | null;
  empty_reason?: string | null;
}

export type PreviewMode = "full_snapshot" | "legacy_summary" | "metadata_only";

export interface ReportMetadata {
  report_id: string;
  invention_id: string;
  invention_title?: string | null;
  invention_status?: string | null;
  analysis_id?: string | null;
  search_run_id?: string | null;
  report_title: string;
  file_name: string;
  file_size_bytes: number;
  mime_type: string;
  generation_status: "pending" | "completed" | "failed";
  report_version: number;
  page_count?: number | null;
  sha256_checksum?: string | null;
  duplicate_reused: boolean;
  sections_available?: ReportSectionAvailability | null;
  report_options?: Record<string, unknown> | null;
  error_message?: string | null;
  legal_disclaimer: string;
  preview_available?: boolean;
  preview_mode?: PreviewMode | null;
  preview_sections?: ReportPreviewSection[];
  generated_at: string;
}

export interface ReportListResponse {
  invention_id: string;
  total: number;
  items: ReportMetadata[];
}

export interface GlobalReportListResponse {
  total: number;
  limit: number;
  offset: number;
  items: ReportMetadata[];
}

export interface GenerateReportPayload {
  force_regenerate?: boolean;
  include_appendix_urls?: boolean;
  max_sources?: number;
  confidentiality_label?: string;
}

export interface ReportDeleteResponse {
  report_id: string;
  deleted: boolean;
  message: string;
}

export interface AdminSystemHealth {
  postgres_status: string;
  redis_status: string;
  rate_limit_backend: string;
}

export interface AdminDashboardStats {
  total_users: number;
  active_users: number;
  admin_users: number;
  total_inventions: number;
  total_analyses: number;
  total_prior_art_searches: number;
  total_comparisons: number;
  total_reports: number;
  open_support_tickets: number;
  in_progress_support_tickets: number;
}

export interface AdminActivityLogItem {
  activity_id: string;
  actor_user_id?: string | null;
  actor_name?: string | null;
  actor_email?: string | null;
  action: string;
  target_type: string;
  target_id: string;
  summary: string;
  details_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminDashboardResponse {
  stats: AdminDashboardStats;
  system_health: AdminSystemHealth;
  recent_activity: AdminActivityLogItem[];
}

export interface AdminUserActivityCounts {
  invention_count: number;
  analysis_count: number;
  search_run_count: number;
  report_count: number;
  support_ticket_count: number;
}

export interface AdminUserSummary {
  user_id: string;
  name: string;
  email: string;
  role: UserRole;
  user_category: string;
  organization?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  activity: AdminUserActivityCounts;
}

export interface AdminUserDetail extends AdminUserSummary {
  recent_admin_actions: AdminActivityLogItem[];
}

export interface AdminUserListResponse {
  items: AdminUserSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface AdminActivityListResponse {
  items: AdminActivityLogItem[];
  total: number;
  limit: number;
  offset: number;
}

export type TopicLevel = "beginner" | "intermediate" | "advanced";
export type ProgressStatus = "not_started" | "in_progress" | "completed";

export interface AuthoritativeSourceRef {
  source_title: string;
  url: string;
  last_reviewed?: string | null;
  verification_status: "official_guidance" | "introductory_educational";
}

export interface TopicContentSection {
  heading: string;
  body: string;
  key_points: string[];
}

export interface LearningTopicSummary {
  topic_id: string;
  slug: string;
  title: string;
  category: string;
  level: TopicLevel;
  summary: string;
  estimated_read_minutes: number;
  progress_status: ProgressStatus;
  progress_percent: number;
  is_bookmarked: boolean;
  last_viewed_at?: string | null;
}

export interface LearningTopicListResponse {
  items: LearningTopicSummary[];
  total: number;
  total_topics: number;
  completed_count: number;
  in_progress_count: number;
  bookmarked_count: number;
  recently_viewed: LearningTopicSummary[];
  educational_disclaimer: string;
}

export interface LearningTopicDetail extends LearningTopicSummary {
  content_sections: TopicContentSection[];
  authoritative_sources: AuthoritativeSourceRef[];
  related_topics: LearningTopicSummary[];
  educational_disclaimer: string;
}

export interface LearningCategoryItem {
  category: string;
  topic_count: number;
  levels: TopicLevel[];
}

export interface LearningCategoryListResponse {
  items: LearningCategoryItem[];
  total: number;
}

export interface BookmarkItem {
  bookmark_id: string;
  topic_id: string;
  slug: string;
  title: string;
  category: string;
  level: TopicLevel;
  summary: string;
  created_at: string;
}

export interface BookmarkListResponse {
  items: BookmarkItem[];
  total: number;
}

export type TicketCategory =
  | "Account"
  | "Invention Submission"
  | "AI Analysis"
  | "Prior-Art Discovery"
  | "Similarity Comparison"
  | "PDF Reports"
  | "Technical Issue"
  | "Other";

export type TicketPriority = "low" | "medium" | "high" | "urgent";
export type TicketStatus =
  | "Open"
  | "In Progress"
  | "Waiting for User"
  | "Resolved"
  | "Closed";

export interface SupportMessage {
  message_id: string;
  ticket_id: string;
  sender_user_id?: string | null;
  sender_name?: string | null;
  sender_role: "user" | "admin";
  body: string;
  attachment_file_name?: string | null;
  attachment_mime_type?: string | null;
  attachment_size_bytes?: number | null;
  created_at: string;
}

export interface SupportTicketSummary {
  ticket_id: string;
  ticket_number: string;
  user_id: string;
  user_name?: string | null;
  user_email?: string | null;
  assigned_admin_id?: string | null;
  assigned_admin_name?: string | null;
  subject: string;
  description: string;
  category: TicketCategory;
  priority: TicketPriority;
  status: TicketStatus;
  message_count: number;
  created_at: string;
  updated_at: string;
  resolved_at?: string | null;
}

export interface SupportTicketDetail extends SupportTicketSummary {
  messages: SupportMessage[];
}

export interface SupportTicketListResponse {
  items: SupportTicketSummary[];
  total: number;
  limit: number;
  offset: number;
}

export type DataSourceHealthStatus =
  | "healthy"
  | "degraded"
  | "unavailable"
  | "disabled"
  | "not_configured";

export interface AdminDataSource {
  source_config_id: string;
  provider_key: string;
  display_name: string;
  source_type: string;
  is_enabled: boolean;
  requires_api_key: boolean;
  api_key_configured: boolean;
  api_key_env_var?: string | null;
  max_results: number;
  timeout_seconds: number;
  endpoint_display: string;
  last_health_status?: string | null;
  last_health_checked_at?: string | null;
  last_health_error?: string | null;
  runtime_config_note: string;
  updated_at: string;
}

export interface AdminDataSourceListResponse {
  items: AdminDataSource[];
  total: number;
}

export interface AdminUpdateDataSourcePayload {
  display_name?: string;
  is_enabled?: boolean;
  max_results?: number;
  timeout_seconds?: number;
}

export interface AdminDataSourceHealthCheckResponse {
  data_source: AdminDataSource;
  status: DataSourceHealthStatus;
  summary: string;
  duration_ms: number;
  checked_at: string;
}

export type SystemLogLevel = "INFO" | "WARNING" | "ERROR";

export interface AdminSystemLogItem {
  log_id: string;
  user_id?: string | null;
  level: string;
  module: string;
  message: string;
  has_metadata: boolean;
  created_at: string;
}

export interface AdminSystemLogDetail extends AdminSystemLogItem {
  metadata_json?: Record<string, unknown> | null;
}

export interface AdminSystemLogListResponse {
  items: AdminSystemLogItem[];
  total: number;
  limit: number;
  offset: number;
  available_modules: string[];
}

export type PipelineStage =
  | "queued"
  | "validating_documents"
  | "extracting_features"
  | "discovering_prior_art"
  | "comparing_results"
  | "generating_report"
  | "completed"
  | "failed"
  | string;

export type PipelineStatus =
  | "queued"
  | "processing"
  | "completed"
  | "completed_with_warnings"
  | "failed"
  | string;

export interface PipelineStartRequest {
  invention_id: string;
  generate_report?: boolean;
  force_rerun?: boolean;
  include_appendix_urls?: boolean;
}

export interface PipelineStartResponse {
  analysis_id: string;
  invention_id: string;
  execution_mode: string;
  status: PipelineStatus;
  current_stage: PipelineStage;
  progress_percent: number;
  generate_report: boolean;
  completed_stages: string[];
  execution_note: string;
  legal_disclaimer: string;
  started_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PipelineStatusResponse {
  analysis_id: string;
  invention_id: string;
  execution_mode: string;
  status: PipelineStatus;
  current_stage: PipelineStage;
  progress_percent: number;
  generate_report: boolean;
  completed_stages: string[];
  stage_results: Record<string, unknown>;
  warnings: string[];
  error_message?: string | null;
  legal_disclaimer: string;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PipelineHistoryItem {
  analysis_id: string;
  invention_id: string;
  invention_title: string;
  invention_status: string;
  execution_mode: string;
  status: PipelineStatus;
  current_stage: PipelineStage;
  progress_percent: number;
  generate_report: boolean;
  completed_stages: string[];
  warnings: string[];
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PipelineHistoryListResponse {
  items: PipelineHistoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface PipelineRetryResponse {
  analysis_id: string;
  invention_id: string;
  retry_mode: "resumed" | "restarted";
  resumed_from_stage: string;
  reused_stages: string[];
  previous_attempts_count: number;
  status: PipelineStatus;
  current_stage: PipelineStage;
  progress_percent: number;
  completed_stages: string[];
  updated_at: string;
}
