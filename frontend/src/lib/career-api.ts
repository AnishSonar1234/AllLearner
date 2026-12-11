import { api } from "@/lib/api";
import type {
  AssistantChatRequest,
  AssistantChatResponse,
  CalendarEvent,
  CalendarEventInput,
  CalendarEventListResponse,
  DashboardSummary,
  HealthResponse,
  JobFilters,
  JobRecommendationResponse,
  Profile,
  ProfileUpdate,
  ResumeAnalyzeResponse,
  ResumeHistoryResponse,
  Roadmap,
  RoadmapGenerateRequest,
  RoadmapListResponse,
  RoleListResponse,
  SkillGapResponse,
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

export async function fetchJobRecommendations(
  filters: JobFilters = {},
): Promise<JobRecommendationResponse> {
  const { data } = await api.get<JobRecommendationResponse>("/jobs/recommendations", {
    params: {
      search: filters.search || undefined,
      level: filters.level || undefined,
      remote: filters.remote || undefined,
      skills: filters.skills || undefined,
      limit: filters.limit ?? 20,
    },
  });
  return data;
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

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await api.get<DashboardSummary>("/analytics/summary");
  return data;
}
