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
      jobs: [],
      total: 0,
      profile_skills: ["React", "TypeScript"],
      generated_at: now,
      disclaimer: "Curated sample roles.",
      source: "curated",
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
    generateRoadmap: vi.fn(),
    fetchLatestRoadmap: vi.fn(async () => null),
    fetchRoadmaps: vi.fn(async () => ({ items: [], total: 0 })),
    updateRoadmapTask: vi.fn(),
    deleteRoadmap: vi.fn(async () => undefined),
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

  it("renders job feed source selector and calendar export", async () => {
    persistSession();
    await renderAt("/app/jobs");
    expect(await screen.findByLabelText(/job feed source/i)).toBeInTheDocument();

    await renderAt("/app/calendar");
    expect(await screen.findByRole("button", { name: /export \.ics/i })).toBeInTheDocument();
  });
});
