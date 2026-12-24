import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { NotificationBell } from "@/components/notification-bell";
import { CalendarPage } from "@/pages/calendar-page";
import * as careerApi from "@/lib/career-api";

vi.mock("@/lib/career-api", () => ({
  fetchCalendarEvents: vi.fn(),
  fetchCalendarReminders: vi.fn(),
  fetchCalendarPreferences: vi.fn(),
  saveCalendarPreferences: vi.fn(),
  createCalendarEventChecked: vi.fn(),
  updateCalendarEvent: vi.fn(),
  deleteCalendarEvent: vi.fn(),
  rescheduleCalendarEvent: vi.fn(),
  generateAiTimetable: vi.fn(),
  recoverMissedTasks: vi.fn(),
  exportCalendarIcs: vi.fn(),
  fetchNotifications: vi.fn(),
  markNotificationRead: vi.fn(),
  markAllNotificationsRead: vi.fn(),
  deleteNotificationItem: vi.fn(),
}));

describe("Week 6 Smart Calendar & Notifications", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(careerApi.fetchCalendarEvents).mockResolvedValue({
      items: [
        {
          id: "ev-1",
          title: "FastAPI Study Block",
          description: "Build CRUD endpoints",
          event_date: new Date().toISOString().slice(0, 10),
          start_time: "18:00:00",
          end_time: "19:00:00",
          event_type: "learning",
          priority: "high",
          source: "ai_timetable",
          reminder_minutes: 30,
          completed: false,
          status: "scheduled",
          is_locked: false,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
      total: 1,
    });
    vi.mocked(careerApi.fetchCalendarReminders).mockResolvedValue({ items: [], total: 0 });
    vi.mocked(careerApi.fetchCalendarPreferences).mockResolvedValue({
      user_id: "u-1",
      timezone: "UTC",
      daily_study_hours: 2,
      weekly_study_hours: 10,
      preferred_study_days: ["mon", "tue", "wed", "thu", "fri"],
      preferred_start_time: "18:00:00",
      preferred_end_time: "21:00:00",
      session_duration_minutes: 60,
      break_duration_minutes: 15,
      default_reminder_minutes: 30,
      email_notifications: true,
      in_app_notifications: true,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });
    vi.mocked(careerApi.generateAiTimetable).mockResolvedValue({
      mode: "deterministic",
      model: null,
      strategy_summary: "Scheduled 1 non-overlapping session.",
      timezone: "UTC",
      start_date: new Date().toISOString().slice(0, 10),
      end_date: new Date().toISOString().slice(0, 10),
      created_events: [],
      created_sessions: [],
      skipped_tasks: [],
      preserved_existing_count: 1,
      total_scheduled_minutes: 60,
      roadmap_title: "Backend Developer",
      warnings: [],
    });
    vi.mocked(careerApi.fetchNotifications).mockResolvedValue({
      items: [
        {
          id: "n-1",
          notification_type: "learning_milestone",
          severity: "success",
          title: "Module completed: SQL Basics",
          message: "Progress is now 50%.",
          action_url: "/app/roadmap",
          metadata_json: {},
          is_read: false,
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      unread_count: 1,
    });
    vi.mocked(careerApi.markAllNotificationsRead).mockResolvedValue();
  });

  it("renders Smart Calendar with FullCalendar views and AI Timetable dialog", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <CalendarPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Smart Calendar")).toBeInTheDocument();
    expect(await screen.findByText("month")).toBeInTheDocument();
    expect(screen.getByText("week")).toBeInTheDocument();
    expect(screen.getByText("day")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /AI Timetable/i }));
    expect(await screen.findByText("AI Timetable Generator")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Generate timetable/i }));

    await waitFor(() => {
      expect(careerApi.generateAiTimetable).toHaveBeenCalledTimes(1);
    });
  });

  it("renders notification bell unread count and marks all read", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <NotificationBell />
      </MemoryRouter>,
    );

    const bell = await screen.findByRole("button", { name: /Notifications \(1 unread\)/i });
    await user.click(bell);

    expect(await screen.findByText("Module completed: SQL Basics")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Mark all/i }));

    await waitFor(() => {
      expect(careerApi.markAllNotificationsRead).toHaveBeenCalledTimes(1);
    });
  });
});
