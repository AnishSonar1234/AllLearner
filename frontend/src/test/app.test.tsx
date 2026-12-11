import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "@/App";

const authMock = vi.hoisted(() => {
  const sessionFixture = {
    access_token: "test-access-token",
    refresh_token: "test-refresh-token",
    token_type: "bearer",
    expires_in: 3600,
    expires_at: Math.floor(Date.now() / 1000) + 3600,
    user: {
      id: "11111111-1111-1111-1111-111111111111",
      email: "ada@example.com",
      user_metadata: { full_name: "Ada Lovelace" },
      app_metadata: {},
      aud: "authenticated",
      created_at: new Date().toISOString(),
      last_sign_in_at: new Date().toISOString(),
    },
  };

  const state: { session: typeof sessionFixture | null } = { session: null };
  const listeners: Array<(event: string, session: unknown) => void> = [];

  return { sessionFixture, state, listeners };
});

vi.mock("@/lib/supabase", () => {
  const supabaseMock = {
    auth: {
      getSession: vi.fn(async () => ({
        data: { session: authMock.state.session },
        error: null,
      })),
      onAuthStateChange: vi.fn((callback: (event: string, session: unknown) => void) => {
        authMock.listeners.push(callback);
        return { data: { subscription: { unsubscribe: vi.fn() } } };
      }),
      signInWithPassword: vi.fn(async () => {
        authMock.state.session = authMock.sessionFixture;
        return { data: { session: authMock.sessionFixture }, error: null };
      }),
      signUp: vi.fn(async () => ({ data: { session: null }, error: null })),
      signOut: vi.fn(async () => {
        authMock.state.session = null;
        for (const listener of authMock.listeners) listener("SIGNED_OUT", null);
        return { error: null };
      }),
      resetPasswordForEmail: vi.fn(async () => ({ error: null })),
      updateUser: vi.fn(async () => ({ error: null })),
    },
  };

  return {
    isSupabaseConfigured: true,
    supabase: supabaseMock,
    requireSupabase: () => supabaseMock,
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
    fetchJobRecommendations: vi.fn(async () => ({
      jobs: [],
      total: 0,
      profile_skills: ["React", "TypeScript"],
      generated_at: now,
      disclaimer: "Curated sample roles.",
    })),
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
    generateRoadmap: vi.fn(),
    fetchLatestRoadmap: vi.fn(async () => null),
    fetchRoadmaps: vi.fn(async () => ({ items: [], total: 0 })),
    updateRoadmapTask: vi.fn(),
    deleteRoadmap: vi.fn(async () => undefined),
    fetchCalendarEvents: vi.fn(async () => ({ items: [], total: 0 })),
    createCalendarEvent: vi.fn(),
    updateCalendarEvent: vi.fn(),
    deleteCalendarEvent: vi.fn(async () => undefined),
    fetchDashboardSummary: vi.fn(async () => summary),
    fetchHealth: vi.fn(),
  };
});

async function renderAt(route: string) {
  window.history.pushState({}, "", route);
  const result = render(<App />);
  // Let AuthProvider's initial getSession() settle inside act.
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
  return result;
}

beforeEach(() => {
  authMock.state.session = null;
  authMock.listeners.length = 0;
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
    authMock.state.session = authMock.sessionFixture;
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
    authMock.state.session = authMock.sessionFixture;
    await renderAt("/app/dashboard");

    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
    for (const label of ["Dashboard", "Job Matches", "Skill Gaps", "Roadmap", "Calendar", "Progress"]) {
      expect(screen.getAllByRole("link", { name: label }).length).toBeGreaterThan(0);
    }
  });
});
