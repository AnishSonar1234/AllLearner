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

export type CalendarEventSource = "manual" | "ai_timetable" | "roadmap" | "interview";
export type CalendarEventStatus = "scheduled" | "completed" | "missed" | "rescheduled";
export type StudySessionStatus =
  | "scheduled"
  | "completed"
  | "missed"
  | "rescheduled"
  | "cancelled";
export type WeekdayCode = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";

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
  priority?: PriorityLevel;
  source?: CalendarEventSource;
  roadmap_id?: string | null;
  module_id?: string | null;
  skill?: string;
  timezone?: string;
  is_locked?: boolean;
  status?: CalendarEventStatus;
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
  priority?: PriorityLevel;
  source?: CalendarEventSource;
  skill?: string;
  timezone?: string;
  is_locked?: boolean;
  status?: CalendarEventStatus;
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

export interface JobsStatsSummary {
  recommended_count: number;
  saved_count: number;
  top_match_score: number;
  avg_match_score: number;
}

export interface ApplicationsStatsSummary {
  total: number;
  saved: number;
  applied: number;
  interviewing: number;
  selected: number;
  rejected: number;
  upcoming_interviews: number;
  interview_rate_pct: number;
}

export interface LearningHoursSummary {
  total_hours: number;
  this_week_hours: number;
  planned_this_week_hours: number;
  completed_sessions: number;
  missed_sessions: number;
  scheduled_sessions: number;
}

export interface SkillCompletionSummary {
  completion_pct: number;
  confirmed_skills: number;
  strong_skills: number;
  intermediate_skills: number;
  beginner_skills: number;
  missing_skills: number;
}

export interface WeeklyProductivityPoint {
  label: string;
  start_date: string;
  completed_tasks: number;
  learning_hours: number;
  productivity_score: number;
}

export interface CalendarStatsSummary {
  upcoming_count: number;
  missed_count?: number;
  next_event: CalendarEvent | null;
  upcoming_events?: CalendarEvent[];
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
  jobs?: JobsStatsSummary;
  applications?: ApplicationsStatsSummary;
  learning?: LearningHoursSummary;
  skill_completion?: SkillCompletionSummary;
  calendar: CalendarStatsSummary;
  activity: ActivityPoint[];
  weekly_productivity?: WeeklyProductivityPoint[];
  ats_trend: ScorePoint[];
  skill_breakdown: SkillCategoryPoint[];
  unread_notifications?: number;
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

// ---------------------------------------------------------------------------
// Week 5: AI Skill Gap Analyzer, Verified Courses & Dynamic Learning Planner
// ---------------------------------------------------------------------------

export type ProficiencyLevel = "strong" | "intermediate" | "beginner" | "missing";
export type SkillSource =
  | "user_confirmed"
  | "assessment"
  | "roadmap_completed"
  | "profile_unverified"
  | "resume_unverified"
  | "missing";
export type CourseResourceType = "docs" | "course" | "youtube" | "tutorial" | "project";
export type DifficultyLevel = "beginner" | "intermediate" | "advanced";
export type PriorityLevel = "high" | "medium" | "low";
export type TopicStatus = "not_started" | "in_progress" | "completed";
export type LearningRoadmapStatus = "active" | "completed" | "archived";

export interface PlannerCourse {
  id: string;
  skill: string;
  title: string;
  provider: string;
  resource_type: CourseResourceType;
  url: string;
  difficulty: DifficultyLevel;
  estimated_hours: number;
  is_free: boolean;
  verified: boolean;
  description: string;
  tags: string[];
}

export interface PlannerCourseListResponse {
  items: PlannerCourse[];
  total: number;
}

export interface SkillAssessmentInput {
  skill: string;
  proficiency: ProficiencyLevel;
  evidence_notes?: string;
}

export interface SkillAssessment {
  id: string;
  skill: string;
  proficiency: ProficiencyLevel;
  confidence_score: number;
  source: string;
  evidence_notes: string;
  user_confirmed: boolean;
  last_assessed_at: string;
}

export interface SkillAssessmentListResponse {
  items: SkillAssessment[];
  total: number;
}

export interface ClassifiedSkillItem {
  skill: string;
  importance: "core" | "advanced" | "tool";
  required_proficiency: ProficiencyLevel;
  current_proficiency: ProficiencyLevel;
  proficiency_source: SkillSource;
  user_confirmed: boolean;
  needs_confirmation: boolean;
  resume_mentioned: boolean;
  gap_score: number;
  priority: PriorityLevel;
  confidence_score: number;
  evidence_notes: string;
  courses: PlannerCourse[];
}

export interface SkillClassificationCounts {
  strong: number;
  intermediate: number;
  beginner: number;
  missing: number;
  total: number;
  unconfirmed: number;
}

export interface AIProjectSuggestion {
  title: string;
  description: string;
  skills_practiced: string[];
  difficulty: DifficultyLevel;
  estimated_hours: number;
}

export interface AISkillAnalysis {
  missing_technical_skills: string[];
  weak_areas: string[];
  readiness_summary: string;
  priority_skills: string[];
  recommended_projects: AIProjectSuggestion[];
  contextual_recommendations: string[];
  mode: "ai" | "deterministic";
  model?: string | null;
}

export interface SkillAnalysisResponse {
  target_role: string;
  target_job_id?: string | null;
  target_job_title?: string | null;
  readiness_score: number;
  counts: SkillClassificationCounts;
  skills: ClassifiedSkillItem[];
  ai_analysis: AISkillAnalysis;
  unverified_notice: string;
  disclaimer: string;
  analyzed_at: string;
}

export interface DailyTaskItem {
  id: string;
  day: string;
  title: string;
  skill: string;
  duration_minutes: number;
  kind: "learn" | "practice" | "project" | "review";
  completed: boolean;
  hours_spent: number;
  notes: string;
}

export interface RoadmapModule {
  id: string;
  roadmap_id: string;
  week_number: number;
  order_index: number;
  title: string;
  weekly_goal: string;
  focus_skills: string[];
  priority: PriorityLevel;
  estimated_hours: number;
  daily_tasks: DailyTaskItem[];
  practical_exercises: string[];
  project_milestone: string;
  courses: PlannerCourse[];
  status: TopicStatus;
  progress_pct: number;
  completed_tasks: number;
  total_tasks: number;
}

export interface LearningRoadmap {
  id: string;
  target_role: string;
  target_job_id?: string | null;
  title: string;
  summary: string;
  hours_per_week: number;
  duration_weeks: number;
  career_priorities: string[];
  ai_analysis: AISkillAnalysis;
  readiness_score: number;
  progress_pct: number;
  total_tasks: number;
  completed_tasks: number;
  generation_mode: "ai" | "deterministic";
  generation_model?: string | null;
  version: number;
  is_active: boolean;
  status: LearningRoadmapStatus;
  modules: RoadmapModule[];
  created_at: string;
  updated_at: string;
}

export interface LearningRoadmapListResponse {
  items: LearningRoadmap[];
  total: number;
}

export interface LearningRoadmapGenerateRequest {
  target_role: string;
  target_job_id?: string | null;
  current_skills?: string[];
  hours_per_week: number;
  duration_weeks: number;
  career_priorities: string[];
  include_ai: boolean;
}

export interface LearningRoadmapRegenerateRequest {
  hours_per_week?: number;
  duration_weeks?: number;
  career_priorities?: string[];
  include_ai?: boolean;
}

export interface TopicProgressUpdateRequest {
  status?: TopicStatus;
  completed?: boolean;
  hours_spent?: number;
  notes?: string;
  include_ai_recommendations?: boolean;
}

export interface DynamicTopicUpdateResponse {
  roadmap: LearningRoadmap;
  updated_module_id: string;
  updated_topic_key: string;
  updated_skill: string;
  recalculated_readiness_score: number;
  remaining_gaps: string[];
  promoted_skills: string[];
  adjusted_module_priorities: Record<string, PriorityLevel>;
  contextual_recommendations: string[];
  recommendation_mode: "ai" | "deterministic";
}

// ---------------------------------------------------------------------------
// Week 6: Smart Calendar, AI Timetable, Study Sessions, Preferences & Notifications
// ---------------------------------------------------------------------------

export interface UserPreferences {
  user_id: string;
  timezone: string;
  daily_study_hours: number;
  weekly_study_hours: number;
  preferred_study_days: WeekdayCode[];
  preferred_start_time: string;
  preferred_end_time: string;
  session_duration_minutes: number;
  break_duration_minutes: number;
  default_reminder_minutes: number;
  email_notifications: boolean;
  in_app_notifications: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserPreferencesUpdate {
  timezone?: string;
  daily_study_hours?: number;
  weekly_study_hours?: number;
  preferred_study_days?: WeekdayCode[];
  preferred_start_time?: string;
  preferred_end_time?: string;
  session_duration_minutes?: number;
  break_duration_minutes?: number;
  default_reminder_minutes?: number;
  email_notifications?: boolean;
  in_app_notifications?: boolean;
}

export interface StudySession {
  id: string;
  calendar_event_id?: string | null;
  roadmap_id?: string | null;
  module_id?: string | null;
  topic_key?: string | null;
  title: string;
  skill: string;
  priority: PriorityLevel;
  session_date: string;
  start_time: string;
  end_time: string;
  timezone: string;
  planned_minutes: number;
  actual_minutes: number;
  status: StudySessionStatus;
  source: "manual" | "ai_timetable" | "roadmap";
  notes: string;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface StudySessionListResponse {
  items: StudySession[];
  total: number;
  total_planned_minutes: number;
  total_actual_minutes: number;
}

export interface TimetableConflictNote {
  task_title: string;
  reason: string;
}

export interface TimetableGenerateRequest {
  start_date?: string;
  days?: number;
  roadmap_id?: string | null;
  include_ai?: boolean;
  regenerate?: boolean;
  preserve_existing?: boolean;
  max_sessions?: number;
}

export interface TimetableGenerateResponse {
  mode: "ai" | "deterministic";
  model?: string | null;
  strategy_summary: string;
  timezone: string;
  start_date: string;
  end_date: string;
  created_events: CalendarEvent[];
  created_sessions: StudySession[];
  skipped_tasks: TimetableConflictNote[];
  preserved_existing_count: number;
  total_scheduled_minutes: number;
  roadmap_id?: string | null;
  roadmap_title: string;
  warnings: string[];
}

export interface RescheduleEventRequest {
  event_date: string;
  start_time?: string | null;
  end_time?: string | null;
  allow_overlap?: boolean;
}

export interface RecoverMissedResponse {
  recovered_events: CalendarEvent[];
  unscheduled: TimetableConflictNote[];
  timezone: string;
  message: string;
}

export type NotificationType =
  | "upcoming_task"
  | "missed_deadline"
  | "learning_milestone"
  | "application_update"
  | "system";

export type NotificationSeverity = "info" | "success" | "warning" | "error";

export interface NotificationItem {
  id: string;
  notification_type: NotificationType;
  severity: NotificationSeverity;
  title: string;
  message: string;
  action_url?: string | null;
  metadata_json: Record<string, unknown>;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}
