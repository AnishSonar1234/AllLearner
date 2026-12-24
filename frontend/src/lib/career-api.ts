import { API_BASE_URL, api } from "@/lib/api";
import {
  AUTH_EXPIRED_EVENT,
  clearStoredSession,
  getStoredToken,
} from "@/lib/auth-storage";
import type {
  ApplicationCreateInput,
  ApplicationItem,
  ApplicationListResponse,
  ApplicationStatus,
  ApplicationUpdateInput,
  AssistantChatRequest,
  AssistantChatResponse,
  CalendarEvent,
  CalendarEventInput,
  CalendarEventListResponse,
  CalendarReminderListResponse,
  ContextJobsResponse,
  ConversationDetail,
  ConversationListResponse,
  ConversationSummary,
  DashboardSummary,
  DynamicTopicUpdateResponse,
  HealthResponse,
  JobFilters,
  JobMatch,
  JobRecommendationResponse,
  JobSyncResponse,
  LearningRoadmap,
  LearningRoadmapGenerateRequest,
  LearningRoadmapListResponse,
  LearningRoadmapRegenerateRequest,
  NotificationItem,
  NotificationListResponse,
  PlannerCourseListResponse,
  Profile,
  ProfileUpdate,
  RagReindexResponse,
  RagStatusResponse,
  RecoverMissedResponse,
  RescheduleEventRequest,
  ResumeAnalyzeResponse,
  ResumeHistoryResponse,
  ResumeImproveRequest,
  ResumeImproveResponse,
  Roadmap,
  RoadmapGenerateRequest,
  RoadmapListResponse,
  RoleListResponse,
  SavedJob,
  SavedJobListResponse,
  SkillAnalysisResponse,
  SkillAssessmentInput,
  SkillAssessmentListResponse,
  SkillGapResponse,
  SourceReference,
  StudySessionListResponse,
  TimetableGenerateRequest,
  TimetableGenerateResponse,
  TokenUsage,
  TopicProgressUpdateRequest,
  UserPreferences,
  UserPreferencesUpdate,
} from "@/types";

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>("/health");
  return data;
}

export async function fetchProfile(): Promise<Profile> {
  const { data } = await api.get<Profile>("/profiles/me");
  return data;
}

export async function patchProfile(payload: ProfileUpdate): Promise<Profile> {
  const { data } = await api.patch<Profile>("/profiles/me", payload);
  return data;
}

export async function analyzeResume(file: File): Promise<ResumeAnalyzeResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await api.post<ResumeAnalyzeResponse>("/resumes/analyze", form, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60000,
  });
  return data;
}

export async function fetchResumeHistory(): Promise<ResumeHistoryResponse> {
  const { data } = await api.get<ResumeHistoryResponse>("/resumes/history");
  return data;
}

export async function removeResume(id: string): Promise<void> {
  await api.delete(`/resumes/${id}`);
}

function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function downloadResumeFile(id: string, filename: string): Promise<void> {
  const { data } = await api.get<Blob>(`/resumes/${id}/download`, {
    responseType: "blob",
  });
  triggerBlobDownload(data, filename);
}

export async function fetchJobRecommendations(
  filters: JobFilters = {},
): Promise<JobRecommendationResponse> {
  const { data } = await api.get<JobRecommendationResponse>("/jobs/recommendations", {
    params: {
      search: filters.search || undefined,
      role: filters.role || undefined,
      company: filters.company || undefined,
      location: filters.location || undefined,
      work_mode: filters.work_mode || undefined,
      level: filters.level || undefined,
      remote: filters.remote || undefined,
      skills: filters.skills || undefined,
      skill_filter: filters.skill_filter || undefined,
      sort_by: filters.sort_by || undefined,
      sort_order: filters.sort_order || undefined,
      page: filters.page ?? 1,
      page_size: filters.page_size ?? filters.limit ?? 12,
      source: filters.source || undefined,
      include_ai: filters.include_ai || undefined,
    },
  });
  return data;
}

export async function syncJobFeeds(payload?: {
  sources?: string[];
  query?: string;
  limit_per_provider?: number;
}): Promise<JobSyncResponse> {
  const { data } = await api.post<JobSyncResponse>("/jobs/sync", payload ?? {});
  return data;
}

export async function fetchJobDetail(jobId: string, includeAi = false): Promise<JobMatch> {
  const { data } = await api.get<JobMatch>(`/jobs/${encodeURIComponent(jobId)}`, {
    params: { include_ai: includeAi || undefined },
  });
  return data;
}

export async function analyzeJobMatch(jobId: string, refreshAi = true): Promise<JobMatch> {
  const { data } = await api.post<JobMatch>(`/jobs/${encodeURIComponent(jobId)}/analyze-match`, {
    refresh_ai: refreshAi,
  });
  return data;
}

export async function fetchSavedJobs(): Promise<SavedJobListResponse> {
  const { data } = await api.get<SavedJobListResponse>("/jobs/saved");
  return data;
}

export async function saveJob(jobId: string, notes = ""): Promise<SavedJob> {
  const { data } = await api.post<SavedJob>(`/jobs/${encodeURIComponent(jobId)}/save`, {
    notes,
  });
  return data;
}

export async function unsaveJob(jobId: string): Promise<void> {
  await api.delete(`/jobs/${encodeURIComponent(jobId)}/save`);
}

export async function fetchApplications(
  status?: ApplicationStatus | "",
): Promise<ApplicationListResponse> {
  const { data } = await api.get<ApplicationListResponse>("/applications", {
    params: { status: status || undefined },
  });
  return data;
}

export async function createApplication(
  payload: ApplicationCreateInput,
): Promise<ApplicationItem> {
  const { data } = await api.post<ApplicationItem>("/applications", payload);
  return data;
}

export async function updateApplication(
  applicationId: string,
  payload: ApplicationUpdateInput,
): Promise<ApplicationItem> {
  const { data } = await api.patch<ApplicationItem>(
    `/applications/${encodeURIComponent(applicationId)}`,
    payload,
  );
  return data;
}

export async function deleteApplication(applicationId: string): Promise<void> {
  await api.delete(`/applications/${encodeURIComponent(applicationId)}`);
}

export async function fetchRoles(): Promise<RoleListResponse> {
  const { data } = await api.get<RoleListResponse>("/skills/roles");
  return data;
}

export async function fetchSkillGap(role: string, skills?: string): Promise<SkillGapResponse> {
  const { data } = await api.get<SkillGapResponse>("/skills/gap", {
    params: { role, skills: skills || undefined },
  });
  return data;
}

export async function chatWithAssistant(
  payload: AssistantChatRequest,
): Promise<AssistantChatResponse> {
  const { data } = await api.post<AssistantChatResponse>("/assistant/chat", payload);
  return data;
}

export interface AssistantStreamHandlers {
  onMeta?: (
    meta: Pick<
      AssistantChatResponse,
      | "mode"
      | "suggested_prompts"
      | "disclaimer"
      | "sources"
      | "rag_backend"
      | "conversation_id"
      | "conversation_title"
      | "model"
    >,
  ) => void;
  onDelta?: (delta: string) => void;
  signal?: AbortSignal;
}

export async function streamAssistantChat(
  payload: AssistantChatRequest,
  handlers: AssistantStreamHandlers = {},
): Promise<AssistantChatResponse> {
  const token = getStoredToken();
  const response = await fetch(`${API_BASE_URL}/assistant/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
    signal: handlers.signal,
  });

  if (response.status === 401 && token) {
    clearStoredSession();
    if (typeof window !== "undefined") {
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    }
    throw new Error("Your session may have expired. Please sign in again.");
  }

  if (!response.ok || !response.body) {
    throw new Error(`Request failed with status ${response.status}.`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let accumulated = "";
  let finalPayload: AssistantChatResponse | null = null;
  let latestMeta: Pick<
    AssistantChatResponse,
    | "mode"
    | "suggested_prompts"
    | "disclaimer"
    | "sources"
    | "rag_backend"
    | "conversation_id"
    | "conversation_title"
    | "model"
  > = {
    mode: "guided",
    suggested_prompts: [],
    disclaimer: "",
    sources: [],
    rag_backend: null,
    conversation_id: null,
    conversation_title: null,
    model: null,
  };

  const processBlock = (block: string) => {
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!dataLines.length) return;
    const parsed = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
    if (eventName === "meta") {
      latestMeta = {
        mode: parsed.mode === "ai" ? "ai" : "guided",
        suggested_prompts: Array.isArray(parsed.suggested_prompts)
          ? (parsed.suggested_prompts as string[])
          : [],
        disclaimer: typeof parsed.disclaimer === "string" ? parsed.disclaimer : "",
        sources: Array.isArray(parsed.sources) ? (parsed.sources as SourceReference[]) : [],
        rag_backend: typeof parsed.rag_backend === "string" ? parsed.rag_backend : null,
        conversation_id:
          typeof parsed.conversation_id === "string" ? parsed.conversation_id : null,
        conversation_title:
          typeof parsed.conversation_title === "string" ? parsed.conversation_title : null,
        model: typeof parsed.model === "string" ? parsed.model : null,
      };
      handlers.onMeta?.(latestMeta);
    } else if (eventName === "delta" && typeof parsed.delta === "string") {
      accumulated += parsed.delta;
      handlers.onDelta?.(parsed.delta);
    } else if (eventName === "done") {
      finalPayload = {
        reply: typeof parsed.reply === "string" ? parsed.reply : accumulated,
        mode: parsed.mode === "ai" ? "ai" : latestMeta.mode,
        suggested_prompts: Array.isArray(parsed.suggested_prompts)
          ? (parsed.suggested_prompts as string[])
          : latestMeta.suggested_prompts,
        disclaimer:
          typeof parsed.disclaimer === "string" ? parsed.disclaimer : latestMeta.disclaimer,
        sources: Array.isArray(parsed.sources)
          ? (parsed.sources as SourceReference[])
          : latestMeta.sources,
        rag_backend:
          typeof parsed.rag_backend === "string" ? parsed.rag_backend : latestMeta.rag_backend,
        conversation_id:
          typeof parsed.conversation_id === "string"
            ? parsed.conversation_id
            : latestMeta.conversation_id,
        conversation_title:
          typeof parsed.conversation_title === "string"
            ? parsed.conversation_title
            : latestMeta.conversation_title,
        model: typeof parsed.model === "string" ? parsed.model : latestMeta.model,
        usage:
          parsed.usage && typeof parsed.usage === "object"
            ? (parsed.usage as TokenUsage)
            : null,
      };
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (part.trim()) processBlock(part);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }

  return (
    finalPayload ?? {
      reply: accumulated,
      mode: latestMeta.mode,
      suggested_prompts: latestMeta.suggested_prompts,
      disclaimer: latestMeta.disclaimer,
      sources: latestMeta.sources,
      rag_backend: latestMeta.rag_backend,
      conversation_id: latestMeta.conversation_id,
      conversation_title: latestMeta.conversation_title,
      model: latestMeta.model,
      usage: null,
    }
  );
}

export async function fetchConversations(): Promise<ConversationListResponse> {
  const { data } = await api.get<ConversationListResponse>("/assistant/conversations");
  return data;
}

export async function createConversation(title = "New conversation"): Promise<ConversationSummary> {
  const { data } = await api.post<ConversationSummary>("/assistant/conversations", { title });
  return data;
}

export async function fetchConversationDetail(
  conversationId: string,
): Promise<ConversationDetail> {
  const { data } = await api.get<ConversationDetail>(
    `/assistant/conversations/${encodeURIComponent(conversationId)}`,
  );
  return data;
}

export async function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  const { data } = await api.patch<ConversationSummary>(
    `/assistant/conversations/${encodeURIComponent(conversationId)}`,
    { title },
  );
  return data;
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await api.delete(`/assistant/conversations/${encodeURIComponent(conversationId)}`);
}

export async function improveResumeSection(
  payload: ResumeImproveRequest,
): Promise<ResumeImproveResponse> {
  const { data } = await api.post<ResumeImproveResponse>(
    "/assistant/resume-improve",
    payload,
  );
  return data;
}

export async function fetchRagStatus(): Promise<RagStatusResponse> {
  const { data } = await api.get<RagStatusResponse>("/assistant/rag/status");
  return data;
}

export async function reindexRag(): Promise<RagReindexResponse> {
  const { data } = await api.post<RagReindexResponse>("/assistant/rag/reindex");
  return data;
}

export async function fetchContextJobs(): Promise<ContextJobsResponse> {
  const { data } = await api.get<ContextJobsResponse>("/assistant/context-jobs");
  return data;
}

export async function generateRoadmap(payload: RoadmapGenerateRequest): Promise<Roadmap> {
  const { data } = await api.post<Roadmap>("/roadmaps/generate", payload);
  return data;
}

export async function fetchLatestRoadmap(): Promise<Roadmap | null> {
  try {
    const { data } = await api.get<Roadmap>("/roadmaps/latest");
    return data;
  } catch (error: unknown) {
    if (
      typeof error === "object" &&
      error !== null &&
      "response" in error &&
      (error as { response?: { status?: number } }).response?.status === 404
    ) {
      return null;
    }
    throw error;
  }
}

export async function fetchRoadmaps(): Promise<RoadmapListResponse> {
  const { data } = await api.get<RoadmapListResponse>("/roadmaps");
  return data;
}

export async function updateRoadmapTask(
  roadmapId: string,
  taskId: string,
  completed: boolean,
): Promise<Roadmap> {
  const { data } = await api.patch<Roadmap>(
    `/roadmaps/${roadmapId}/tasks/${taskId}`,
    { completed },
  );
  return data;
}

export async function deleteRoadmap(roadmapId: string): Promise<void> {
  await api.delete(`/roadmaps/${roadmapId}`);
}

export async function fetchCalendarEvents(
  start: string,
  end: string,
): Promise<CalendarEventListResponse> {
  const { data } = await api.get<CalendarEventListResponse>("/calendar/events", {
    params: { start, end },
  });
  return data;
}

export async function createCalendarEvent(payload: CalendarEventInput): Promise<CalendarEvent> {
  const { data } = await api.post<CalendarEvent>("/calendar/events", payload);
  return data;
}

export async function updateCalendarEvent(
  id: string,
  payload: Partial<CalendarEventInput>,
): Promise<CalendarEvent> {
  const { data } = await api.patch<CalendarEvent>(`/calendar/events/${id}`, payload);
  return data;
}

export async function deleteCalendarEvent(id: string): Promise<void> {
  await api.delete(`/calendar/events/${id}`);
}

export async function fetchCalendarReminders(
  horizonHours = 168,
): Promise<CalendarReminderListResponse> {
  const { data } = await api.get<CalendarReminderListResponse>("/calendar/reminders", {
    params: { horizon_hours: horizonHours },
  });
  return data;
}

export async function exportCalendarIcs(): Promise<void> {
  const { data } = await api.get<Blob>("/calendar/events/export.ics", {
    responseType: "blob",
  });
  triggerBlobDownload(data, "career-compass-calendar.ics");
}

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>("/analytics/summary");
  return data;
}

// ---------------------------------------------------------------------------
// Week 5: AI Skill Gap Analyzer, Verified Courses & Dynamic Learning Planner
// ---------------------------------------------------------------------------

export async function fetchSkillAnalysis(params: {
  role?: string;
  job_id?: string | null;
  skills?: string;
  include_ai?: boolean;
}): Promise<SkillAnalysisResponse> {
  const { data } = await api.get<SkillAnalysisResponse>("/planner/skills/analysis", {
    params: {
      role: params.role || undefined,
      job_id: params.job_id || undefined,
      skills: params.skills || undefined,
      include_ai: params.include_ai ?? true,
    },
  });
  return data;
}

export async function fetchSkillAssessments(): Promise<SkillAssessmentListResponse> {
  const { data } = await api.get<SkillAssessmentListResponse>("/planner/skills/assessments");
  return data;
}

export async function saveSkillAssessments(
  assessments: SkillAssessmentInput[],
): Promise<SkillAssessmentListResponse> {
  const { data } = await api.put<SkillAssessmentListResponse>("/planner/skills/assessments", {
    assessments,
  });
  return data;
}

export async function fetchPlannerCourses(params?: {
  skill?: string;
  resource_type?: string;
  difficulty?: string;
  q?: string;
  limit?: number;
}): Promise<PlannerCourseListResponse> {
  const { data } = await api.get<PlannerCourseListResponse>("/planner/courses", {
    params: {
      skill: params?.skill || undefined,
      resource_type: params?.resource_type || undefined,
      difficulty: params?.difficulty || undefined,
      q: params?.q || undefined,
      limit: params?.limit ?? 80,
    },
  });
  return data;
}

export async function generateLearningRoadmap(
  payload: LearningRoadmapGenerateRequest,
): Promise<LearningRoadmap> {
  const { data } = await api.post<LearningRoadmap>("/planner/roadmaps/generate", payload, {
    timeout: 60000,
  });
  return data;
}

export async function fetchLatestLearningRoadmap(): Promise<LearningRoadmap | null> {
  try {
    const { data } = await api.get<LearningRoadmap>("/planner/roadmaps/latest");
    return data;
  } catch (error: unknown) {
    if (
      typeof error === "object" &&
      error !== null &&
      "response" in error &&
      (error as { response?: { status?: number } }).response?.status === 404
    ) {
      return null;
    }
    throw error;
  }
}

export async function fetchLearningRoadmaps(): Promise<LearningRoadmapListResponse> {
  const { data } = await api.get<LearningRoadmapListResponse>("/planner/roadmaps");
  return data;
}

export async function regenerateLearningRoadmap(
  roadmapId: string,
  payload: LearningRoadmapRegenerateRequest,
): Promise<LearningRoadmap> {
  const { data } = await api.post<LearningRoadmap>(
    `/planner/roadmaps/${encodeURIComponent(roadmapId)}/regenerate`,
    payload,
    { timeout: 60000 },
  );
  return data;
}

export async function updatePlannerTopic(
  roadmapId: string,
  moduleId: string,
  topicKey: string,
  payload: TopicProgressUpdateRequest,
): Promise<DynamicTopicUpdateResponse> {
  const { data } = await api.patch<DynamicTopicUpdateResponse>(
    `/planner/roadmaps/${encodeURIComponent(roadmapId)}/modules/${encodeURIComponent(moduleId)}/topics/${encodeURIComponent(topicKey)}`,
    payload,
  );
  return data;
}

export async function deleteLearningRoadmap(roadmapId: string): Promise<void> {
  await api.delete(`/planner/roadmaps/${encodeURIComponent(roadmapId)}`);
}

// ---------------------------------------------------------------------------
// Week 6: Smart Calendar, AI Timetable, Preferences, Sessions & Notifications
// ---------------------------------------------------------------------------

export async function createCalendarEventChecked(
  payload: CalendarEventInput,
  checkConflicts = true,
): Promise<CalendarEvent> {
  const { data } = await api.post<CalendarEvent>("/calendar/events", payload, {
    params: { check_conflicts: checkConflicts },
  });
  return data;
}

export async function rescheduleCalendarEvent(
  eventId: string,
  payload: RescheduleEventRequest,
): Promise<CalendarEvent> {
  const { data } = await api.post<CalendarEvent>(
    `/calendar/events/${encodeURIComponent(eventId)}/reschedule`,
    payload,
  );
  return data;
}

export async function fetchCalendarPreferences(): Promise<UserPreferences> {
  const { data } = await api.get<UserPreferences>("/calendar/preferences");
  return data;
}

export async function saveCalendarPreferences(
  payload: UserPreferencesUpdate,
): Promise<UserPreferences> {
  const { data } = await api.put<UserPreferences>("/calendar/preferences", payload);
  return data;
}

export async function fetchStudySessions(params?: {
  start?: string;
  end?: string;
  status?: string;
}): Promise<StudySessionListResponse> {
  const { data } = await api.get<StudySessionListResponse>("/calendar/sessions", {
    params,
  });
  return data;
}

export async function generateAiTimetable(
  payload: TimetableGenerateRequest,
): Promise<TimetableGenerateResponse> {
  const { data } = await api.post<TimetableGenerateResponse>(
    "/calendar/timetable/generate",
    payload,
    { timeout: 60000 },
  );
  return data;
}

export async function recoverMissedTasks(payload?: {
  start_date?: string;
  days?: number;
}): Promise<RecoverMissedResponse> {
  const { data } = await api.post<RecoverMissedResponse>(
    "/calendar/timetable/recover-missed",
    payload ?? { days: 7 },
  );
  return data;
}

export async function fetchNotifications(params?: {
  unread_only?: boolean;
  limit?: number;
  sync?: boolean;
}): Promise<NotificationListResponse> {
  const { data } = await api.get<NotificationListResponse>("/notifications", {
    params: {
      unread_only: params?.unread_only || undefined,
      limit: params?.limit ?? 30,
      sync: params?.sync ?? true,
    },
  });
  return data;
}

export async function markNotificationRead(
  notificationId: string,
  isRead = true,
): Promise<NotificationItem> {
  const { data } = await api.patch<NotificationItem>(
    `/notifications/${encodeURIComponent(notificationId)}/read`,
    null,
    { params: { is_read: isRead } },
  );
  return data;
}

export async function markAllNotificationsRead(): Promise<void> {
  await api.post("/notifications/read-all");
}

export async function deleteNotificationItem(notificationId: string): Promise<void> {
  await api.delete(`/notifications/${encodeURIComponent(notificationId)}`);
}
