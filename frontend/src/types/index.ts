export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
  last_sign_in_at: string | null;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

export interface ForgotPasswordResponse {
  message: string;
  reset_token?: string | null;
  reset_url?: string | null;
}

export interface Profile {
  id: string;
  email: string;
  full_name: string;
  headline: string;
  target_role: string;
  location: string;
  bio: string;
  avatar_url: string | null;
  skills: string[];
  created_at: string;
  updated_at: string;
}

export interface ProfileUpdate {
  full_name?: string;
  headline?: string;
  target_role?: string;
  location?: string;
  bio?: string;
  avatar_url?: string | null;
  skills?: string[];
}

export interface ResumeSection {
  name: string;
  present: boolean;
}

export interface ResumeSkillGroups {
  detected: string[];
  matched: string[];
  missing: string[];
}

export interface ResumeStats {
  word_count: number;
  character_count: number;
  estimated_pages: number;
  has_email: boolean;
  has_phone: boolean;
  has_links: boolean;
}

export interface ResumeAnalysis {
  ats_score: number;
  grade: string;
  summary: string;
  sections: ResumeSection[];
  skills: ResumeSkillGroups;
  strengths: string[];
  suggestions: string[];
  stats: ResumeStats;
  keywords: string[];
}

export interface ResumeAnalyzeResponse {
  id: string | null;
  filename: string;
  analyzed_at: string;
  persisted: boolean;
  has_file?: boolean;
  analysis: ResumeAnalysis;
}

export interface ResumeHistoryItem {
  id: string;
  filename: string;
  ats_score: number;
  created_at: string;
  has_file?: boolean;
  analysis: ResumeAnalysis;
}

export interface ResumeHistoryResponse {
  items: ResumeHistoryItem[];
  total: number;
}

export type WorkMode = "remote" | "hybrid" | "onsite";
export type ApplicationStatus = "saved" | "applied" | "interviewing" | "selected" | "rejected";
export type JobSortField = "match" | "recent" | "salary" | "company";
export type JobSortOrder = "asc" | "desc";

export interface ScoreBreakdown {
  skill_score: number;
  semantic_score: number;
  experience_score: number;
  education_score: number;
}

export interface AIJobAnalysis {
  strengths: string[];
  gaps_to_address: string[];
  tailoring_tips: string[];
  interview_focus: string[];
  mode: string;
  model?: string | null;
}

export interface JobMatch {
  id: string;
  external_id?: string | null;
  source?: string;
  title: string;
  company: string;
  company_details?: Record<string, string>;
  location: string;
  work_mode?: WorkMode;
  remote: boolean;
  level: "entry" | "mid" | "senior";
  min_experience_years?: number | null;
  max_experience_years?: number | null;
  experience_requirements?: string;
  education_requirement?: string;
  employment_type: string;
  salary_range: string;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string;
  category: string;
  description: string;
  responsibilities?: string[];
  required_skills: string[];
  preferred_skills: string[];
  posted_days_ago: number;
  posted_at?: string | null;
  match_score: number;
  match_label: string;
  matched_skills: string[];
  missing_skills: string[];
  experience_compatibility?: string;
  education_compatibility?: string;
  recommendation_explanation?: string;
  score_breakdown?: ScoreBreakdown;
  ai_analysis?: AIJobAnalysis;
  ai_enhanced?: boolean;
  apply_url?: string | null;
  is_saved?: boolean;
  application_status?: ApplicationStatus | null;
  application_id?: string | null;
}

export interface JobRecommendationResponse {
  jobs: JobMatch[];
  total: number;
  page?: number;
  page_size?: number;
  total_pages?: number;
  profile_skills: string[];
  generated_at: string;
  disclaimer: string;
  source?: string;
  available_sources?: string[];
}

export interface JobSyncResponse {
  inserted: number;
  updated: number;
  skipped_duplicates: number;
  total_fetched: number;
  providers: Record<string, string>;
}

export interface SavedJob {
  id: string;
  job_id: string;
  notes: string;
  saved_at: string;
  job: JobMatch;
}

export interface SavedJobListResponse {
  items: SavedJob[];
  total: number;
}

export interface ApplicationItem {
  id: string;
  job_id: string;
  status: ApplicationStatus;
  notes: string;
  applied_at: string | null;
  interview_date: string | null;
  created_at: string;
  updated_at: string;
  job: JobMatch;
}

export interface ApplicationListResponse {
  items: ApplicationItem[];
  total: number;
  summary: Record<string, number>;
}

export interface ApplicationCreateInput {
  job_id: string;
  status?: ApplicationStatus;
  notes?: string;
  applied_at?: string | null;
  interview_date?: string | null;
}

export interface ApplicationUpdateInput {
  status?: ApplicationStatus;
  notes?: string;
  applied_at?: string | null;
  interview_date?: string | null;
  clear_interview_date?: boolean;
}

export interface LearningResource {
  title: string;
  url: string;
  type: string;
}

export interface RoleSummary {
  slug: string;
  name: string;
  description: string;
  core_skills: string[];
  advanced_skills: string[];
  tools: string[];
}

export interface RoleListResponse {
  roles: RoleSummary[];
  total: number;
}

export interface SkillGapItem {
  skill: string;
  importance: "core" | "advanced" | "tool";
  priority: "high" | "medium" | "low";
  resources: LearningResource[];
}

export interface SkillGapResponse {
  role: RoleSummary;
  readiness_score: number;
  matched_skills: string[];
  strengths: string[];
  gaps: SkillGapItem[];
  recommended_focus: string[];
  next_steps: string[];
}

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface SourceReference {
  ref: string;
  source_type: string;
  source_id?: string;
  source_label: string;
  snippet: string;
  score: number;
  metadata?: Record<string, unknown>;
}

export interface ChatMessage {
  id?: string;
  role: "user" | "assistant";
  content: string;
  mode?: "ai" | "guided" | null;
  model?: string | null;
  sources?: SourceReference[];
  usage?: TokenUsage | null;
  created_at?: string;
}

export interface AssistantContext {
  target_role?: string | null;
  skills?: string[];
  recent_resume_score?: number | null;
  resume_id?: string | null;
  job_id?: string | null;
  job_title?: string | null;
  job_description?: string | null;
}

export interface AssistantChatRequest {
  message: string;
  history: ChatMessage[];
  context: AssistantContext;
  conversation_id?: string | null;
  use_rag?: boolean;
  model?: string | null;
}

export interface AssistantChatResponse {
  reply: string;
  mode: "ai" | "guided";
  suggested_prompts: string[];
  disclaimer: string;
  conversation_id?: string | null;
  conversation_title?: string | null;
  model?: string | null;
  usage?: TokenUsage | null;
  sources?: SourceReference[];
  rag_backend?: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  message_count: number;
  last_message_at: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationListResponse {
  items: ConversationSummary[];
  total: number;
}

export interface ConversationDetail {
  id: string;
  title: string;
  context_metadata: Record<string, unknown>;
  last_message_at: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export type ResumeImproveAction =
  | "rewrite"
  | "grammar"
  | "achievement"
  | "keywords"
  | "project";

export type ResumeSectionType =
  | "summary"
  | "experience"
  | "projects"
  | "skills"
  | "education"
  | "other";

export interface ResumeImproveRequest {
  section_type: ResumeSectionType;
  action: ResumeImproveAction;
  content: string;
  target_role?: string | null;
  job_id?: string | null;
  job_description?: string | null;
  model?: string | null;
}

export interface ResumeImproveResponse {
  section_type: ResumeSectionType;
  action: ResumeImproveAction;
  original_text: string;
  improved_text: string;
  changes_made: string[];
  added_keywords: string[];
  suggested_keywords: string[];
  warnings: string[];
  mode: "ai" | "guided";
  model?: string | null;
  usage?: TokenUsage | null;
  disclaimer: string;
}

export interface RagStatusResponse {
  backend: string;
  pgvector_available: boolean;
  embedding_provider: string;
  embedding_model: string;
  embedding_dimensions: number;
  indexed_chunks: number;
}

export interface RagReindexResponse {
  backend: string;
  embedding_provider: string;
  embedding_model: string;
  indexed_chunks: number;
}

export interface ContextJobOption {
  id: string;
  title: string;
  company: string;
  source_tag: string;
  match_score?: number | null;
  application_status?: string | null;
}

export interface ContextJobsResponse {
  items: ContextJobOption[];
}

export interface RoadmapTask {
  id: string;
  title: string;
  completed: boolean;
}

export interface RoadmapStage {
  id: string;
  title: string;
  duration: string;
  focus: string[];
  tasks: RoadmapTask[];
  resources: LearningResource[];
}

export interface Roadmap {
  id: string | null;
  target_role: string;
  summary: string;
  stages: RoadmapStage[];
  total_tasks: number;
  completed_tasks: number;
  progress_pct: number;
  created_at: string | null;
  updated_at: string | null;
  persisted: boolean;
}

export interface RoadmapGenerateRequest {
  target_role: string;
  current_skills: string[];
  hours_per_week: number;
}

export interface RoadmapListResponse {
  items: Roadmap[];
  total: number;
}

export type CalendarEventType =
  | "learning"
  | "interview"
  | "application"
  | "networking"
  | "other";

export interface CalendarEvent {
  id: string;
  title: string;
  description: string;
  event_date: string;
  start_time: string | null;
  end_time: string | null;
  event_type: CalendarEventType;
  reminder_minutes: number | null;
  completed: boolean;
  created_at: string;
  updated_at: string;
}

export interface CalendarEventInput {
  title: string;
  description?: string;
  event_date: string;
  start_time?: string | null;
  end_time?: string | null;
  event_type: CalendarEventType;
  reminder_minutes?: number | null;
  completed?: boolean;
}

export interface CalendarEventListResponse {
  items: CalendarEvent[];
  total: number;
}

export interface CalendarReminderItem {
  event: CalendarEvent;
  starts_at: string;
  remind_at: string;
  due: boolean;
  minutes_until_start: number;
}

export interface CalendarReminderListResponse {
  items: CalendarReminderItem[];
  total: number;
}

export interface ResumeStatsSummary {
  count: number;
  best_score: number;
  latest_score: number;
  latest_at: string | null;
}

export interface RoadmapStatsSummary {
  active: boolean;
  target_role: string;
  total_tasks: number;
  completed_tasks: number;
  progress_pct: number;
}

export interface CalendarStatsSummary {
  upcoming_count: number;
  next_event: CalendarEvent | null;
}

export interface ActivityPoint {
  label: string;
  start_date: string;
  resumes: number;
  events: number;
  roadmaps: number;
  total: number;
}

export interface ScorePoint {
  label: string;
  score: number;
  date: string;
}

export interface SkillCategoryPoint {
  category: string;
  count: number;
}

export interface DashboardSummary {
  profile_completion: number;
  skills_tracked: number;
  target_role: string;
  resume: ResumeStatsSummary;
  roadmap: RoadmapStatsSummary;
  calendar: CalendarStatsSummary;
  activity: ActivityPoint[];
  ats_trend: ScorePoint[];
  skill_breakdown: SkillCategoryPoint[];
  recommendations: string[];
  generated_at: string;
}

export interface HealthComponent {
  status: string;
  message: string;
  configured: boolean;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  components: Record<string, HealthComponent>;
}

export interface JobFilters {
  search?: string;
  role?: string;
  company?: string;
  location?: string;
  work_mode?: WorkMode | "";
  level?: "entry" | "mid" | "senior" | "";
  remote?: boolean;
  skills?: string;
  skill_filter?: string;
  sort_by?: JobSortField;
  sort_order?: JobSortOrder;
  page?: number;
  page_size?: number;
  limit?: number;
  source?: string;
  include_ai?: boolean;
}
