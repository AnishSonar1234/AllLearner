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

export interface JobMatch {
  id: string;
  title: string;
  company: string;
  location: string;
  remote: boolean;
  level: "entry" | "mid" | "senior";
  employment_type: string;
  salary_range: string;
  category: string;
  description: string;
  required_skills: string[];
  preferred_skills: string[];
  posted_days_ago: number;
  match_score: number;
  match_label: string;
  matched_skills: string[];
  missing_skills: string[];
  apply_url?: string | null;
}

export interface JobRecommendationResponse {
  jobs: JobMatch[];
  total: number;
  profile_skills: string[];
  generated_at: string;
  disclaimer: string;
  source?: "curated" | "live";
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

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AssistantContext {
  target_role?: string | null;
  skills?: string[];
  recent_resume_score?: number | null;
}

export interface AssistantChatRequest {
  message: string;
  history: ChatMessage[];
  context: AssistantContext;
}

export interface AssistantChatResponse {
  reply: string;
  mode: "ai" | "guided";
  suggested_prompts: string[];
  disclaimer: string;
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
  level?: "entry" | "mid" | "senior" | "";
  remote?: boolean;
  skills?: string;
  limit?: number;
  source?: "curated" | "live";
}
