import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "@/App";

const authMock = vi.hoisted(() => {
  const userFixture = {
    id: "11111111-1111-1111-1111-111111111111",
    email: "ada@example.com",
    full_name: "Ada Lovelace",
    role: "authenticated",
    created_at: new Date().toISOString(),
    last_sign_in_at: new Date().toISOString(),
  };

  return { userFixture };
});

const TOKEN_KEY = "acc.access_token";
const USER_KEY = "acc.auth_user";

function persistSession() {
  window.localStorage.setItem(TOKEN_KEY, "test-access-token");
  window.localStorage.setItem(USER_KEY, JSON.stringify(authMock.userFixture));
}

vi.mock("@/lib/auth", () => {
  const readUser = () => {
    const raw = window.localStorage.getItem(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as typeof authMock.userFixture;
    } catch {
      return null;
    }
  };
  const persist = () => {
    window.localStorage.setItem(TOKEN_KEY, "test-access-token");
    window.localStorage.setItem(USER_KEY, JSON.stringify(authMock.userFixture));
    return authMock.userFixture;
  };
  const clear = () => {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
  };

  return {
    AUTH_EXPIRED_EVENT: "acc:auth-expired",
    hasStoredToken: () => Boolean(window.localStorage.getItem(TOKEN_KEY)),
    getStoredUser: readUser,
    clearStoredSession: clear,
    fetchCurrentUser: vi.fn(async () => authMock.userFixture),
    signIn: vi.fn(async () => persist()),
    signUp: vi.fn(async () => persist()),
    signOut: vi.fn(async () => {
      clear();
    }),
    requestPasswordReset: vi.fn(async () => ({
      message: "If an account exists for that email, a password reset link has been sent.",
      reset_token: null,
      reset_url: null,
    })),
    resetPassword: vi.fn(async () => persist()),
    changePassword: vi.fn(async () => undefined),
    deleteAccount: vi.fn(async () => {
      clear();
    }),
  };
});

vi.mock("@/lib/career-api", () => {
  const now = new Date().toISOString();
  const profile = {
    id: "11111111-1111-1111-1111-111111111111",
    email: "ada@example.com",
    full_name: "Ada Lovelace",
    headline: "Frontend engineer",
    target_role: "Frontend Developer",
    location: "Remote",
    bio: "Building accessible interfaces.",
    avatar_url: null,
    skills: ["React", "TypeScript"],
    created_at: now,
    updated_at: now,
  };

  const summary = {
    profile_completion: 80,
    skills_tracked: 2,
    target_role: "Frontend Developer",
    resume: { count: 0, best_score: 0, latest_score: 0, latest_at: null },
    roadmap: {
      active: false,
      target_role: "",
      total_tasks: 0,
      completed_tasks: 0,
      progress_pct: 0,
    },
    calendar: { upcoming_count: 0, next_event: null },
    activity: ["W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8"].map((label) => ({
      label,
      start_date: "2026-01-01",
      resumes: 0,
      events: 0,
      roadmaps: 0,
      total: 0,
    })),
    ats_trend: [],
    skill_breakdown: [{ category: "Frontend", count: 2 }],
    recommendations: ["Add a target role to sharpen your matches."],
    generated_at: now,
  };

  return {
    fetchProfile: vi.fn(async () => profile),
    patchProfile: vi.fn(async () => profile),
    analyzeResume: vi.fn(),
    fetchResumeHistory: vi.fn(async () => ({ items: [], total: 0 })),
    removeResume: vi.fn(async () => undefined),
    downloadResumeFile: vi.fn(async () => undefined),
    fetchJobRecommendations: vi.fn(async () => ({
      jobs: [
        {
          id: "role-001",
          source: "curated",
          title: "Junior Frontend Engineer",
          company: "Northwind Labs",
          location: "Remote (Global)",
          work_mode: "remote",
          remote: true,
          level: "entry",
          employment_type: "Full-time",
          salary_range: "$65k - $85k",
          category: "Engineering",
          description: "Build React and TypeScript interfaces.",
          responsibilities: ["Build accessible UI components."],
          required_skills: ["React", "Git"],
          preferred_skills: ["TypeScript"],
          posted_days_ago: 2,
          match_score: 84,
          match_label: "Strong match",
          matched_skills: ["React", "TypeScript"],
          missing_skills: ["Git"],
          experience_compatibility: "Strong experience fit",
          education_compatibility: "Meets requirement",
          recommendation_explanation: "Strong match on React and TypeScript.",
          score_breakdown: {
            skill_score: 80,
            semantic_score: 75,
            experience_score: 90,
            education_score: 95,
          },
          ai_analysis: {
            strengths: ["React & TypeScript"],
            gaps_to_address: ["Git workflows"],
            tailoring_tips: ["Highlight UI projects"],
            interview_focus: ["Component architecture"],
            mode: "hybrid_deterministic",
          },
          ai_enhanced: false,
          is_saved: false,
          application_status: null,
          application_id: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 9,
      total_pages: 1,
      profile_skills: ["React", "TypeScript"],
      generated_at: now,
      disclaimer: "Curated sample roles.",
      source: "curated",
      available_sources: ["all", "curated", "live"],
    })),
    syncJobFeeds: vi.fn(async () => ({
      inserted: 1,
      updated: 0,
      skipped_duplicates: 0,
      total_fetched: 1,
      providers: { curated: "ok (1)" },
    })),
    fetchJobDetail: vi.fn(async () => ({
      id: "role-001",
      source: "curated",
      title: "Junior Frontend Engineer",
      company: "Northwind Labs",
      location: "Remote (Global)",
      work_mode: "remote",
      remote: true,
      level: "entry",
      employment_type: "Full-time",
      salary_range: "$65k - $85k",
      category: "Engineering",
      description: "Build React and TypeScript interfaces.",
      responsibilities: ["Build accessible UI components."],
      required_skills: ["React", "Git"],
      preferred_skills: ["TypeScript"],
      posted_days_ago: 2,
      match_score: 84,
      match_label: "Strong match",
      matched_skills: ["React", "TypeScript"],
      missing_skills: ["Git"],
      experience_compatibility: "Strong experience fit",
      education_compatibility: "Meets requirement",
      recommendation_explanation: "Strong match on React and TypeScript.",
      score_breakdown: {
        skill_score: 80,
        semantic_score: 75,
        experience_score: 90,
        education_score: 95,
      },
      ai_analysis: {
        strengths: ["React & TypeScript"],
        gaps_to_address: ["Git workflows"],
        tailoring_tips: ["Highlight UI projects"],
        interview_focus: ["Component architecture"],
        mode: "hybrid_deterministic",
      },
      ai_enhanced: false,
      is_saved: false,
      application_status: null,
      application_id: null,
    })),
    analyzeJobMatch: vi.fn(),
    fetchSavedJobs: vi.fn(async () => ({ items: [], total: 0 })),
    saveJob: vi.fn(async () => ({
      id: "save-1",
      job_id: "role-001",
      notes: "",
      saved_at: now,
      job: {
        id: "role-001",
        title: "Junior Frontend Engineer",
        company: "Northwind Labs",
        location: "Remote (Global)",
        remote: true,
        level: "entry",
        employment_type: "Full-time",
        salary_range: "$65k - $85k",
        category: "Engineering",
        description: "Build React and TypeScript interfaces.",
        required_skills: ["React", "Git"],
        preferred_skills: ["TypeScript"],
        posted_days_ago: 2,
        match_score: 84,
        match_label: "Strong match",
        matched_skills: ["React", "TypeScript"],
        missing_skills: ["Git"],
      },
    })),
    unsaveJob: vi.fn(async () => undefined),
    fetchApplications: vi.fn(async () => ({
      items: [],
      total: 0,
      summary: { saved: 0, applied: 0, interviewing: 0, selected: 0, rejected: 0 },
    })),
    createApplication: vi.fn(async () => ({
      id: "app-1",
      job_id: "role-001",
      status: "applied",
      notes: "",
      applied_at: now,
      interview_date: null,
      created_at: now,
      updated_at: now,
      job: {
        id: "role-001",
        title: "Junior Frontend Engineer",
        company: "Northwind Labs",
        location: "Remote (Global)",
        remote: true,
        level: "entry",
        employment_type: "Full-time",
        salary_range: "$65k - $85k",
        category: "Engineering",
        description: "Build React and TypeScript interfaces.",
        required_skills: ["React", "Git"],
        preferred_skills: ["TypeScript"],
        posted_days_ago: 2,
        match_score: 84,
        match_label: "Strong match",
        matched_skills: ["React", "TypeScript"],
        missing_skills: ["Git"],
      },
    })),
    updateApplication: vi.fn(),
    deleteApplication: vi.fn(async () => undefined),
    fetchRoles: vi.fn(async () => ({
      roles: [
        {
          slug: "frontend-developer",
          name: "Frontend Developer",
          description: "Build user interfaces.",
          core_skills: ["HTML/CSS", "JavaScript", "React"],
          advanced_skills: ["TypeScript"],
          tools: ["Git"],
        },
      ],
      total: 1,
    })),
    fetchSkillGap: vi.fn(),
    chatWithAssistant: vi.fn(),
    streamAssistantChat: vi.fn(async (_payload, handlers) => {
      handlers?.onMeta?.({
        mode: "guided",
        suggested_prompts: ["What skills should I learn next?"],
        disclaimer: "Educational guidance.",
      });
      handlers?.onDelta?.("Focus on ");
      handlers?.onDelta?.("TypeScript.");
      return {
        reply: "Focus on TypeScript.",
        mode: "guided",
        suggested_prompts: ["What skills should I learn next?"],
        disclaimer: "Educational guidance.",
      };
    }),
    fetchConversations: vi.fn(async () => ({
      items: [
        {
          id: "conv-1",
          title: "Backend Interview Prep",
          message_count: 2,
          last_message_at: now,
          created_at: now,
          updated_at: now,
        },
      ],
      total: 1,
    })),
    createConversation: vi.fn(async (title = "New conversation") => ({
      id: "conv-new",
      title,
      message_count: 0,
      last_message_at: now,
      created_at: now,
      updated_at: now,
    })),
    fetchConversationDetail: vi.fn(async () => ({
      id: "conv-1",
      title: "Backend Interview Prep",
      context_metadata: {},
      last_message_at: now,
      created_at: now,
      updated_at: now,
      messages: [
        { id: "m1", role: "user", content: "Prepare interview questions" },
        {
          id: "m2",
          role: "assistant",
          content: "## Interview Prep\n- Explain REST API idempotency.",
          mode: "guided",
          sources: [
            {
              ref: "S1",
              source_type: "resume",
              source_label: "Resume: ada.pdf",
              snippet: "Built React and TypeScript applications.",
              score: 0.82,
            },
          ],
        },
      ],
    })),
    renameConversation: vi.fn(),
    deleteConversation: vi.fn(async () => undefined),
    improveResumeSection: vi.fn(async () => ({
      section_type: "experience",
      action: "achievement",
      original_text: "worked on backend apis",
      improved_text: "- Developed backend APIs — [add verified scope or outcome if available].",
      changes_made: ["Replaced passive opening phrase with direct action verb."],
      added_keywords: ["React"],
      suggested_keywords: ["Kubernetes"],
      warnings: ["Replace bracketed placeholders only with real outcomes."],
      mode: "guided",
      model: null,
      usage: null,
      disclaimer: "Edits preserve your real facts.",
    })),
    fetchRagStatus: vi.fn(async () => ({
      backend: "json_sql",
      pgvector_available: false,
      embedding_provider: "local",
      embedding_model: "hashed-ngram-v1-256",
      embedding_dimensions: 256,
      indexed_chunks: 4,
    })),
    reindexRag: vi.fn(async () => ({
      backend: "json_sql",
      embedding_provider: "local",
      embedding_model: "hashed-ngram-v1-256",
      indexed_chunks: 4,
    })),
    fetchContextJobs: vi.fn(async () => ({
      items: [
        {
          id: "job-1",
          title: "Junior Frontend Engineer",
          company: "Northwind Labs",
          source_tag: "Match",
          match_score: 84,
        },
      ],
    })),
    generateRoadmap: vi.fn(),
    fetchLatestRoadmap: vi.fn(async () => null),
    fetchRoadmaps: vi.fn(async () => ({ items: [], total: 0 })),
    updateRoadmapTask: vi.fn(),
    deleteRoadmap: vi.fn(async () => undefined),
    fetchSkillAnalysis: vi.fn(async () => ({
      target_role: "Frontend Developer",
      readiness_score: 40,
      counts: { strong: 0, intermediate: 0, beginner: 1, missing: 2, total: 3, unconfirmed: 1 },
      skills: [
        {
          skill: "React",
          importance: "core",
          required_proficiency: "strong",
          current_proficiency: "beginner",
          proficiency_source: "resume_unverified",
          user_confirmed: false,
          needs_confirmation: true,
          resume_mentioned: true,
          gap_score: 70,
          priority: "high",
          confidence_score: 25,
          evidence_notes: "Resume keyword only",
          courses: [
            {
              id: "c1",
              skill: "React",
              title: "React: Learn React",
              provider: "React Official",
              resource_type: "docs",
              url: "https://react.dev/learn",
              difficulty: "beginner",
              estimated_hours: 2,
              is_free: true,
              verified: true,
              description: "Official React guide.",
              tags: ["react"],
            },
          ],
        },
        {
          skill: "TypeScript",
          importance: "core",
          required_proficiency: "strong",
          current_proficiency: "missing",
          proficiency_source: "missing",
          user_confirmed: false,
          needs_confirmation: false,
          resume_mentioned: false,
          gap_score: 100,
          priority: "high",
          confidence_score: 0,
          evidence_notes: "",
          courses: [],
        },
      ],
      ai_analysis: {
        missing_technical_skills: ["TypeScript"],
        weak_areas: ["React"],
        readiness_summary: "Confirm your React proficiency and learn TypeScript next.",
        priority_skills: ["TypeScript", "React"],
        recommended_projects: [],
        contextual_recommendations: ["Confirm unverified resume skills first."],
        mode: "deterministic",
        model: null,
      },
      unverified_notice: "1 skill(s) appear in your resume or profile without confirmation.",
      disclaimer: "Proficiency levels are never inferred from keywords alone.",
      analyzed_at: now,
    })),
    fetchSkillAssessments: vi.fn(async () => ({ items: [], total: 0 })),
    saveSkillAssessments: vi.fn(async () => ({ items: [], total: 1 })),
    fetchPlannerCourses: vi.fn(async () => ({
      items: [
        {
          id: "c1",
          skill: "React",
          title: "React: Learn React",
          provider: "React Official",
          resource_type: "docs",
          url: "https://react.dev/learn",
          difficulty: "beginner",
          estimated_hours: 2,
          is_free: true,
          verified: true,
          description: "Official React guide.",
          tags: ["react"],
        },
      ],
      total: 1,
    })),
    generateLearningRoadmap: vi.fn(),
    fetchLatestLearningRoadmap: vi.fn(async () => ({
      id: "lr-1",
      target_role: "Frontend Developer",
      title: "Frontend Developer — 2-Week Learning Plan",
      summary: "Focused weekly plan.",
      hours_per_week: 6,
      duration_weeks: 2,
      career_priorities: ["job_readiness"],
      ai_analysis: {
        missing_technical_skills: ["TypeScript"],
        weak_areas: [],
        readiness_summary: "Start with TypeScript.",
        priority_skills: ["TypeScript"],
        recommended_projects: [],
        contextual_recommendations: ["Prioritize TypeScript fundamentals this week."],
        mode: "deterministic",
        model: null,
      },
      readiness_score: 40,
      progress_pct: 0,
      total_tasks: 1,
      completed_tasks: 0,
      generation_mode: "deterministic",
      generation_model: null,
      version: 1,
      is_active: true,
      status: "active",
      modules: [
        {
          id: "mod-1",
          roadmap_id: "lr-1",
          week_number: 1,
          order_index: 0,
          title: "Week 1: Master TypeScript",
          weekly_goal: "Write strongly typed React components.",
          focus_skills: ["TypeScript"],
          priority: "high",
          estimated_hours: 6,
          daily_tasks: [
            {
              id: "w1-d1",
              day: "Day 1 (Mon)",
              title: "Read TypeScript Handbook",
              skill: "TypeScript",
              duration_minutes: 60,
              kind: "learn",
              completed: false,
              hours_spent: 0,
              notes: "",
            },
          ],
          practical_exercises: ["Convert a JS module to TS."],
          project_milestone: "Typed component library starter.",
          courses: [],
          status: "not_started",
          progress_pct: 0,
          completed_tasks: 0,
          total_tasks: 1,
        },
      ],
      created_at: now,
      updated_at: now,
    })),
    fetchLearningRoadmaps: vi.fn(async () => ({ items: [], total: 0 })),
    regenerateLearningRoadmap: vi.fn(),
    updatePlannerTopic: vi.fn(async () => ({
      roadmap: {
        id: "lr-1",
        target_role: "Frontend Developer",
        title: "Frontend Developer — 2-Week Learning Plan",
        summary: "Focused weekly plan.",
        hours_per_week: 6,
        duration_weeks: 2,
        career_priorities: ["job_readiness"],
        ai_analysis: {
          missing_technical_skills: [],
          weak_areas: [],
          readiness_summary: "Progressing well.",
          priority_skills: [],
          recommended_projects: [],
          contextual_recommendations: ["Great job covering TypeScript!"],
          mode: "deterministic",
          model: null,
        },
        readiness_score: 55,
        progress_pct: 100,
        total_tasks: 1,
        completed_tasks: 1,
        generation_mode: "deterministic",
        generation_model: null,
        version: 1,
        is_active: true,
        status: "completed",
        modules: [],
        created_at: now,
        updated_at: now,
      },
      updated_module_id: "mod-1",
      updated_topic_key: "w1-d1",
      updated_skill: "TypeScript",
      recalculated_readiness_score: 55,
      remaining_gaps: [],
      promoted_skills: ["TypeScript"],
      adjusted_module_priorities: {},
      contextual_recommendations: ["Great job covering TypeScript!"],
      recommendation_mode: "deterministic",
    })),
    deleteLearningRoadmap: vi.fn(async () => undefined),
    fetchCalendarEvents: vi.fn(async () => ({ items: [], total: 0 })),
    createCalendarEvent: vi.fn(),
    updateCalendarEvent: vi.fn(),
    deleteCalendarEvent: vi.fn(async () => undefined),
    fetchCalendarReminders: vi.fn(async () => ({ items: [], total: 0 })),
    exportCalendarIcs: vi.fn(async () => undefined),
    fetchDashboardSummary: vi.fn(async () => summary),
    fetchHealth: vi.fn(),
  };
});

async function renderAt(route: string) {
  window.history.pushState({}, "", route);
  const result = render(<App />);
  // Let AuthProvider's initial session check settle inside act.
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
  return result;
}

beforeEach(() => {
  window.localStorage.clear();
});

describe("public pages", () => {
  it("renders the landing page with the main value proposition", async () => {
    await renderAt("/");
    expect(
      screen.getByRole("heading", { level: 1, name: /career direction/i }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /get started/i }).length).toBeGreaterThan(0);
  });

  it("renders a helpful not-found page for unknown routes", async () => {
    await renderAt("/this-page-does-not-exist");
    expect(screen.getByText(/off the map/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /back to home/i })).toBeInTheDocument();
  });
});

describe("authentication", () => {
  it("redirects anonymous visitors from the app to login", async () => {
    await renderAt("/app/dashboard");
    expect(
      await screen.findByRole("heading", { name: /welcome back/i }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe("/login");
  });

  it("shows validation feedback when the login form is empty", async () => {
    const user = userEvent.setup();
    await renderAt("/login");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    expect(await screen.findByText(/enter a valid email address/i)).toBeInTheDocument();
  });

  it("signs a user in and opens the dashboard", async () => {
    const user = userEvent.setup();
    await renderAt("/login");

    await user.type(screen.getByLabelText(/email address/i), "ada@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "correct-horse-battery");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByText(/profile completion/i)).toBeInTheDocument();
    expect(window.location.pathname).toBe("/app/dashboard");
  });
});

describe("protected navigation", () => {
  it("navigates between protected pages from the sidebar", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/dashboard");

    await screen.findByText(/profile completion/i);
    const resumeLinks = screen.getAllByRole("link", { name: /resume analyzer/i });
    await user.click(resumeLinks[0]);

    expect(
      (await screen.findAllByRole("heading", { name: "Resume Analyzer" })).length,
    ).toBeGreaterThan(0);
    expect(window.location.pathname).toBe("/app/resume");
  });

  it("shows the profile header and main navigation for signed-in users", async () => {
    persistSession();
    await renderAt("/app/dashboard");

    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
    for (const label of ["Dashboard", "Job Matches", "Skill Gaps", "Roadmap", "Calendar", "Progress"]) {
      expect(screen.getAllByRole("link", { name: label }).length).toBeGreaterThan(0);
    }
  });
});

describe("Week 2 product depth", () => {
  it("streams assistant replies and shows mode badge", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/assistant");

    const input = await screen.findByLabelText(/message the career assistant/i);
    await user.type(input, "What next?");
    await user.click(screen.getByRole("button", { name: /send message/i }));

    expect(await screen.findByText("Focus on TypeScript.")).toBeInTheDocument();
    expect(screen.getByText(/guided mode/i)).toBeInTheDocument();
  });

  it("renders markdown headings cleanly and lets users attach a job description", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/assistant");

    const jdBox = await screen.findByLabelText(/job description \(optional\)/i);
    await user.type(jdBox, "Required: React, TypeScript, Testing");
    expect(jdBox).toHaveValue("Required: React, TypeScript, Testing");
  });

  it("renders markdown tables returned by the assistant as HTML tables", async () => {
    const careerApi = await import("@/lib/career-api");
    vi.mocked(careerApi.streamAssistantChat).mockImplementationOnce(async () => ({
      reply: [
        "## Skill Comparison",
        "",
        "| Skill | Status | Note |",
        "| --- | --- | --- |",
        "| React | Demonstrated | Used in frontend project |",
        "| TypeScript | Missing skill | Add typed components |",
      ].join("\n"),
      mode: "guided",
      suggested_prompts: [],
      disclaimer: "Educational guidance.",
    }));

    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/assistant");

    const input = await screen.findByLabelText(/message the career assistant/i);
    await user.type(input, "Create a comparison table of my skills");
    await user.click(screen.getByRole("button", { name: /send message/i }));

    const table = await screen.findByRole("table");
    expect(table).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Skill" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Demonstrated" })).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "Missing skill" })).toBeInTheDocument();
  });

  it("renders job feed source selector and calendar export", async () => {
    persistSession();
    await renderAt("/app/jobs");
    expect(await screen.findByLabelText(/job feed source/i)).toBeInTheDocument();

    await renderAt("/app/calendar");
    expect(await screen.findByRole("button", { name: /export \.ics/i })).toBeInTheDocument();
  });
});

describe("Week 3 job finder and application tracker", () => {
  it("renders job cards, hybrid match details, and tracker tabs", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/jobs");

    expect(await screen.findByText("Junior Frontend Engineer")).toBeInTheDocument();
    expect(screen.getByText("84%")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /details & ai match/i }));
    expect(await screen.findByText(/hybrid compatibility breakdown/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /run groq ai analysis/i })).toBeInTheDocument();
  });
});

describe("Week 4 AI career assistant, RAG and resume improver", () => {
  it("loads conversation history, displays RAG citations, and supports resume improvement", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/assistant");

    // Conversation sidebar and RAG status badge
    expect(await screen.findByText("Backend Interview Prep")).toBeInTheDocument();
    expect(await screen.findByText(/4 RAG chunks indexed/i)).toBeInTheDocument();

    // Open saved conversation and expand retrieved sources
    await user.click(screen.getByText("Backend Interview Prep"));
    expect(await screen.findByText(/Explain REST API idempotency/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retrieved sources \(1\)/i }));
    expect(await screen.findByText(/\[S1\] Resume: ada\.pdf/i)).toBeInTheDocument();

    // Switch to Resume Improver tab and run improvement
    await user.click(screen.getByRole("tab", { name: /resume improver/i }));
    const editor = await screen.findByLabelText(/original section text/i);
    await user.type(editor, "worked on backend apis with python");
    await user.click(screen.getByRole("button", { name: /improve section/i }));

    expect(
      await screen.findByText(/Developed backend APIs/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Kubernetes")).toBeInTheDocument();
    expect(screen.getByText(/anti-fabrication notes/i)).toBeInTheDocument();
  });
});

describe("Week 5 AI skill gap analyzer and dynamic learning planner", () => {
  it("renders classified skill gaps, unverified warning, and proficiency confirmation", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/skill-gap");

    expect(await screen.findByText(/1 unverified skill signal/i)).toBeInTheDocument();
    expect(screen.getByText(/Skill Proficiency Matrix/i)).toBeInTheDocument();
    expect(screen.getByText(/React: Learn React/i)).toBeInTheDocument();

    const confirmButtons = screen.getAllByRole("button", { name: /^confirm$/i });
    await user.click(confirmButtons[0]);
    const careerApi = await import("@/lib/career-api");
    expect(careerApi.saveSkillAssessments).toHaveBeenCalled();
  });

  it("renders weekly learning roadmap timeline, daily tasks, and topic completion", async () => {
    persistSession();
    const user = userEvent.setup();
    await renderAt("/app/roadmap");

    expect(await screen.findByText(/Week 1: Master TypeScript/i)).toBeInTheDocument();
    expect(screen.getByText(/Read TypeScript Handbook/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Read TypeScript Handbook/i }));

    expect(await screen.findByText(/Great job covering TypeScript!/i)).toBeInTheDocument();
    expect(screen.getByText("55%")).toBeInTheDocument();
  });
});
