import * as React from "react";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import interactionPlugin from "@fullcalendar/interaction";
import listPlugin from "@fullcalendar/list";
import timeGridPlugin from "@fullcalendar/timegrid";
import type {
  DatesSetArg,
  EventClickArg,
  EventDropArg,
  EventInput,
} from "@fullcalendar/core";
import type { DateClickArg, EventResizeDoneArg } from "@fullcalendar/interaction";
import { addDays, format, parseISO } from "date-fns";
import {
  AlertTriangle,
  Bell,
  CalendarDays,
  Check,
  Clock,
  Download,
  Loader2,
  Lock,
  Pencil,
  Plus,
  RefreshCw,
  Settings2,
  Sparkles,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { PageError } from "@/components/state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import {
  createCalendarEventChecked,
  deleteCalendarEvent,
  exportCalendarIcs,
  fetchCalendarEvents,
  fetchCalendarPreferences,
  fetchCalendarReminders,
  generateAiTimetable,
  recoverMissedTasks,
  rescheduleCalendarEvent,
  saveCalendarPreferences,
  updateCalendarEvent,
} from "@/lib/career-api";
import { cn, formatDate, formatTime } from "@/lib/utils";
import type {
  CalendarEvent,
  CalendarEventType,
  CalendarReminderItem,
  PriorityLevel,
  TimetableGenerateResponse,
  UserPreferences,
  WeekdayCode,
} from "@/types";

const EVENT_TYPES: CalendarEventType[] = [
  "learning",
  "interview",
  "application",
  "networking",
  "other",
];

const PRIORITIES: PriorityLevel[] = ["high", "medium", "low"];

const WEEKDAY_OPTIONS: { code: WeekdayCode; label: string }[] = [
  { code: "mon", label: "Mon" },
  { code: "tue", label: "Tue" },
  { code: "wed", label: "Wed" },
  { code: "thu", label: "Thu" },
  { code: "fri", label: "Fri" },
  { code: "sat", label: "Sat" },
  { code: "sun", label: "Sun" },
];

const TIMEZONE_OPTIONS = [
  "UTC",
  "Asia/Kolkata",
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Berlin",
  "Asia/Singapore",
  "Asia/Tokyo",
  "Australia/Sydney",
];

const TYPE_HEX: Record<CalendarEventType, string> = {
  learning: "#6366f1",
  interview: "#10b981",
  application: "#f59e0b",
  networking: "#d946ef",
  other: "#64748b",
};

const TYPE_STYLES: Record<CalendarEventType, string> = {
  learning: "bg-indigo-500",
  interview: "bg-emerald-500",
  application: "bg-amber-500",
  networking: "bg-fuchsia-500",
  other: "bg-slate-400",
};

const TYPE_BADGE: Record<
  CalendarEventType,
  "default" | "success" | "warning" | "info" | "secondary"
> = {
  learning: "default",
  interview: "success",
  application: "warning",
  networking: "info",
  other: "secondary",
};

const REMINDER_OPTIONS = [
  { value: "", label: "No reminder" },
  { value: "15", label: "15 minutes before" },
  { value: "30", label: "30 minutes before" },
  { value: "60", label: "1 hour before" },
  { value: "1440", label: "1 day before" },
];

interface EventFormState {
  title: string;
  description: string;
  event_date: string;
  start_time: string;
  end_time: string;
  event_type: CalendarEventType;
  priority: PriorityLevel;
  skill: string;
  reminder_minutes: string;
  is_locked: boolean;
}

function emptyForm(dateStr: string, defaultReminder = 30): EventFormState {
  return {
    title: "",
    description: "",
    event_date: dateStr,
    start_time: "18:00",
    end_time: "19:00",
    event_type: "learning",
    priority: "medium",
    skill: "",
    reminder_minutes: String(defaultReminder),
    is_locked: false,
  };
}

function toFullCalendarEvent(event: CalendarEvent): EventInput {
  const isCompleted = event.completed || event.status === "completed";
  const isMissed = event.status === "missed" && !isCompleted;
  const color = isMissed ? "#ef4444" : isCompleted ? "#94a3b8" : TYPE_HEX[event.event_type];

  if (event.start_time) {
    const startStr = `${event.event_date}T${event.start_time.slice(0, 5)}:00`;
    let endStr: string | undefined;
    if (event.end_time) {
      endStr = `${event.event_date}T${event.end_time.slice(0, 5)}:00`;
    }
    return {
      id: event.id,
      title: `${event.is_locked ? "🔒 " : ""}${event.title}`,
      start: startStr,
      end: endStr,
      allDay: false,
      backgroundColor: color,
      borderColor: color,
      textColor: "#ffffff",
      classNames: isCompleted ? ["line-through", "opacity-75"] : [],
      extendedProps: { raw: event },
    };
  }

  return {
    id: event.id,
    title: `${event.is_locked ? "🔒 " : ""}${event.title}`,
    start: event.event_date,
    allDay: true,
    backgroundColor: color,
    borderColor: color,
    textColor: "#ffffff",
    classNames: isCompleted ? ["line-through", "opacity-75"] : [],
    extendedProps: { raw: event },
  };
}

function formatReminderLabel(minutes: number | null): string | null {
  if (minutes === null || minutes === undefined) return null;
  if (minutes === 0) return "At start";
  if (minutes >= 1440 && minutes % 1440 === 0) return `${minutes / 1440}d before`;
  if (minutes >= 60 && minutes % 60 === 0) return `${minutes / 60}h before`;
  return `${minutes}m before`;
}

export function CalendarPage() {
  useDocumentTitle("Smart Calendar");
  const todayStr = React.useMemo(() => format(new Date(), "yyyy-MM-dd"), []);
  const [range, setRange] = React.useState<{ start: string; end: string }>(() => ({
    start: format(addDays(new Date(), -31), "yyyy-MM-dd"),
    end: format(addDays(new Date(), 45), "yyyy-MM-dd"),
  }));
  const [events, setEvents] = React.useState<CalendarEvent[]>([]);
  const [reminders, setReminders] = React.useState<CalendarReminderItem[]>([]);
  const [prefs, setPrefs] = React.useState<UserPreferences | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [exporting, setExporting] = React.useState(false);

  const [selectedEvent, setSelectedEvent] = React.useState<CalendarEvent | null>(null);
  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [editing, setEditing] = React.useState<CalendarEvent | null>(null);
  const [form, setForm] = React.useState<EventFormState>(() => emptyForm(todayStr));
  const [saving, setSaving] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);

  // AI Timetable dialog state
  const [timetableOpen, setTimetableOpen] = React.useState(false);
  const [ttDays, setTtDays] = React.useState(7);
  const [ttStartDate, setTtStartDate] = React.useState(todayStr);
  const [ttIncludeAi, setTtIncludeAi] = React.useState(true);
  const [ttRegenerate, setTtRegenerate] = React.useState(false);
  const [ttGenerating, setTtGenerating] = React.useState(false);
  const [ttResult, setTtResult] = React.useState<TimetableGenerateResponse | null>(null);
  const [recovering, setRecovering] = React.useState(false);

  // Preferences dialog state
  const [prefsOpen, setPrefsOpen] = React.useState(false);
  const [prefsDraft, setPrefsDraft] = React.useState<Partial<UserPreferences>>({});
  const [savingPrefs, setSavingPrefs] = React.useState(false);

  const load = React.useCallback(
    async (start = range.start, end = range.end) => {
      setLoading(true);
      setError(null);
      try {
        const [eventsRes, remindersRes, prefsRes] = await Promise.all([
          fetchCalendarEvents(start, end),
          fetchCalendarReminders(168).catch(() => ({ items: [], total: 0 })),
          fetchCalendarPreferences().catch(() => null),
        ]);
        setEvents(eventsRes.items);
        setReminders(remindersRes.items);
        if (prefsRes) setPrefs(prefsRes);
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [range.start, range.end],
  );

  React.useEffect(() => {
    void load(range.start, range.end);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [range.start, range.end]);

  const handleDatesSet = (arg: DatesSetArg) => {
    const nextStart = format(arg.start, "yyyy-MM-dd");
    const nextEnd = format(arg.end, "yyyy-MM-dd");
    setRange((prev) =>
      prev.start === nextStart && prev.end === nextEnd ? prev : { start: nextStart, end: nextEnd },
    );
  };

  const openCreate = (dateStr?: string, startTime?: string) => {
    setEditing(null);
    const base = emptyForm(dateStr ?? todayStr, prefs?.default_reminder_minutes ?? 30);
    if (startTime) {
      base.start_time = startTime;
      const [h, m] = startTime.split(":").map(Number);
      const endMin = Math.min(23 * 60 + 45, h * 60 + m + (prefs?.session_duration_minutes ?? 60));
      base.end_time = `${String(Math.floor(endMin / 60)).padStart(2, "0")}:${String(endMin % 60).padStart(2, "0")}`;
    }
    setForm(base);
    setFormError(null);
    setDialogOpen(true);
  };

  const openEdit = (event: CalendarEvent) => {
    setEditing(event);
    setForm({
      title: event.title,
      description: event.description,
      event_date: event.event_date,
      start_time: event.start_time ? event.start_time.slice(0, 5) : "",
      end_time: event.end_time ? event.end_time.slice(0, 5) : "",
      event_type: event.event_type,
      priority: event.priority ?? "medium",
      skill: event.skill ?? "",
      reminder_minutes:
        event.reminder_minutes !== null && event.reminder_minutes !== undefined
          ? String(event.reminder_minutes)
          : "",
      is_locked: Boolean(event.is_locked),
    });
    setFormError(null);
    setDialogOpen(true);
  };

  const handleDateClick = (arg: DateClickArg) => {
    const dateStr = format(arg.date, "yyyy-MM-dd");
    const timeStr = arg.allDay ? undefined : format(arg.date, "HH:mm");
    openCreate(dateStr, timeStr);
  };

  const handleEventClick = (arg: EventClickArg) => {
    const raw = arg.event.extendedProps.raw as CalendarEvent | undefined;
    if (raw) setSelectedEvent(raw);
  };

  const handleEventDrop = async (arg: EventDropArg) => {
    const raw = arg.event.extendedProps.raw as CalendarEvent | undefined;
    if (!raw || !arg.event.start) return;
    const nextDate = format(arg.event.start, "yyyy-MM-dd");
    const nextStart = arg.event.allDay ? null : format(arg.event.start, "HH:mm");
    const nextEnd = arg.event.allDay
      ? null
      : arg.event.end
        ? format(arg.event.end, "HH:mm")
        : raw.end_time?.slice(0, 5) ?? null;

    try {
      const updated = await rescheduleCalendarEvent(raw.id, {
        event_date: nextDate,
        start_time: nextStart,
        end_time: nextEnd,
      });
      setEvents((prev) => prev.map((ev) => (ev.id === updated.id ? updated : ev)));
      setSelectedEvent(updated);
      toast.success("Task rescheduled");
    } catch (err) {
      arg.revert();
      toast.error(getApiErrorMessage(err));
    }
  };

  const handleEventResize = async (arg: EventResizeDoneArg) => {
    const raw = arg.event.extendedProps.raw as CalendarEvent | undefined;
    if (!raw || !arg.event.start || !arg.event.end) return;
    try {
      const updated = await rescheduleCalendarEvent(raw.id, {
        event_date: format(arg.event.start, "yyyy-MM-dd"),
        start_time: format(arg.event.start, "HH:mm"),
        end_time: format(arg.event.end, "HH:mm"),
      });
      setEvents((prev) => prev.map((ev) => (ev.id === updated.id ? updated : ev)));
      toast.success("Duration updated");
    } catch (err) {
      arg.revert();
      toast.error(getApiErrorMessage(err));
    }
  };

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!form.title.trim()) {
      setFormError("Give the event a title.");
      return;
    }
    if (form.start_time && form.end_time && form.end_time <= form.start_time) {
      setFormError("End time must be after start time.");
      return;
    }
    setSaving(true);
    setFormError(null);
    const payload = {
      title: form.title.trim(),
      description: form.description.trim(),
      event_date: form.event_date,
      start_time: form.start_time || null,
      end_time: form.end_time || null,
      event_type: form.event_type,
      priority: form.priority,
      skill: form.skill.trim(),
      reminder_minutes: form.reminder_minutes ? Number(form.reminder_minutes) : null,
      is_locked: form.is_locked,
      timezone: prefs?.timezone || "UTC",
    };

    try {
      if (editing) {
        const next = await updateCalendarEvent(editing.id, payload);
        setSelectedEvent(next);
        toast.success("Event updated");
      } else {
        const next = await createCalendarEventChecked(payload, true);
        setSelectedEvent(next);
        toast.success("Event scheduled");
      }
      setDialogOpen(false);
      await load();
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (event: CalendarEvent) => {
    setBusyId(event.id);
    try {
      const next = await updateCalendarEvent(event.id, { completed: !event.completed });
      setEvents((items) => items.map((item) => (item.id === next.id ? next : item)));
      setSelectedEvent(next);
      toast.success(next.completed ? "Marked complete" : "Reopened task");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (event: CalendarEvent) => {
    if (!window.confirm(`Delete "${event.title}"?`)) return;
    setBusyId(event.id);
    try {
      await deleteCalendarEvent(event.id);
      setEvents((items) => items.filter((item) => item.id !== event.id));
      if (selectedEvent?.id === event.id) setSelectedEvent(null);
      toast.success("Event deleted");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleGenerateTimetable = async () => {
    setTtGenerating(true);
    try {
      const res = await generateAiTimetable({
        start_date: ttStartDate,
        days: ttDays,
        include_ai: ttIncludeAi,
        regenerate: ttRegenerate,
        preserve_existing: true,
      });
      setTtResult(res);
      toast.success(`Scheduled ${res.created_events.length} session(s)`);
      await load();
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setTtGenerating(false);
    }
  };

  const handleRecoverMissed = async () => {
    setRecovering(true);
    try {
      const res = await recoverMissedTasks({ start_date: todayStr, days: 7 });
      toast.success(res.message);
      await load();
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setRecovering(false);
    }
  };

  const openPreferences = () => {
    setPrefsDraft({
      timezone: prefs?.timezone || "UTC",
      daily_study_hours: prefs?.daily_study_hours ?? 2,
      weekly_study_hours: prefs?.weekly_study_hours ?? 10,
      preferred_study_days: prefs?.preferred_study_days ?? ["mon", "tue", "wed", "thu", "fri", "sat"],
      preferred_start_time: (prefs?.preferred_start_time || "18:00").slice(0, 5),
      preferred_end_time: (prefs?.preferred_end_time || "21:00").slice(0, 5),
      session_duration_minutes: prefs?.session_duration_minutes ?? 60,
      break_duration_minutes: prefs?.break_duration_minutes ?? 15,
      default_reminder_minutes: prefs?.default_reminder_minutes ?? 30,
      in_app_notifications: prefs?.in_app_notifications ?? true,
      email_notifications: prefs?.email_notifications ?? true,
    });
    setPrefsOpen(true);
  };

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPrefs(true);
    try {
      const updated = await saveCalendarPreferences(prefsDraft);
      setPrefs(updated);
      setPrefsOpen(false);
      toast.success("Study preferences saved");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setSavingPrefs(false);
    }
  };

  const togglePrefDay = (code: WeekdayCode) => {
    const current = prefsDraft.preferred_study_days ?? [];
    if (current.includes(code)) {
      if (current.length === 1) return;
      setPrefsDraft((prev) => ({
        ...prev,
        preferred_study_days: current.filter((d) => d !== code),
      }));
    } else {
      setPrefsDraft((prev) => ({
        ...prev,
        preferred_study_days: [...current, code],
      }));
    }
  };

  const handleExport = async () => {
    setExporting(true);
    try {
      await exportCalendarIcs();
      toast.success("Calendar exported (.ics)");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setExporting(false);
    }
  };

  const fcEvents = React.useMemo(() => events.map(toFullCalendarEvent), [events]);
  const missedEvents = React.useMemo(
    () => events.filter((ev) => !ev.completed && ev.status === "missed"),
    [events],
  );
  const upcoming = React.useMemo(
    () =>
      events
        .filter((ev) => !ev.completed && ev.status !== "missed" && ev.event_date >= todayStr)
        .slice(0, 6),
    [events, todayStr],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart Calendar"
        description="Daily, weekly & monthly scheduling with AI timetable generation, conflict protection, reminders, and missed-task recovery."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={openPreferences}>
              <Settings2 className="h-4 w-4" /> Preferences
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleExport()}
              disabled={exporting || events.length === 0}
            >
              {exporting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Export .ics
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setTtResult(null);
                setTimetableOpen(true);
              }}
            >
              <Sparkles className="h-4 w-4" /> AI Timetable
            </Button>
            <Button size="sm" onClick={() => openCreate()}>
              <Plus className="h-4 w-4" /> Add task
            </Button>
          </div>
        }
      />

      {missedEvents.length > 0 && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>{missedEvents.length} missed task(s) detected</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span>Reschedule overdue tasks automatically into your next conflict-free slots.</span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => void handleRecoverMissed()}
              disabled={recovering}
            >
              {recovering ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" />
              )}
              Recover Missed Tasks
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {reminders.length > 0 && (
        <Alert>
          <Bell className="h-4 w-4 text-primary" />
          <AlertTitle>Upcoming reminders ({reminders.length})</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center gap-2 pt-1">
            {reminders.slice(0, 4).map((item) => (
              <Badge key={item.event.id} variant={item.due ? "warning" : "secondary"}>
                {item.event.title} ·{" "}
                {formatDate(item.event.event_date, { day: "numeric", month: "short" })}
                {item.due ? " (due)" : ""}
              </Badge>
            ))}
          </AlertDescription>
        </Alert>
      )}

      {error ? (
        <PageError
          title="Could not load your calendar"
          message={error}
          onRetry={() => void load()}
        />
      ) : (
        <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
          <Card>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 space-y-0 border-b pb-3">
              <div>
                <CardTitle className="text-base">Interactive Schedule</CardTitle>
                <CardDescription>
                  Switch Month / Week / Day / List views. Drag events to reschedule with overlap checks.
                  {prefs ? ` · Timezone: ${prefs.timezone}` : ""}
                </CardDescription>
              </div>
              {loading && (
                <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Syncing...
                </span>
              )}
            </CardHeader>
            <CardContent className="p-3 sm:p-4">
              <FullCalendar
                plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
                initialView="dayGridMonth"
                headerToolbar={{
                  left: "prev,next today",
                  center: "title",
                  right: "dayGridMonth,timeGridWeek,timeGridDay,listWeek",
                }}
                events={fcEvents}
                editable
                selectable
                dayMaxEvents={3}
                nowIndicator
                height="auto"
                slotMinTime="06:00:00"
                slotMaxTime="23:00:00"
                firstDay={1}
                datesSet={handleDatesSet}
                dateClick={handleDateClick}
                eventClick={handleEventClick}
                eventDrop={(arg) => void handleEventDrop(arg)}
                eventResize={(arg) => void handleEventResize(arg)}
              />

              <div className="mt-4 flex flex-wrap items-center gap-3 border-t pt-3 text-xs text-muted-foreground">
                {EVENT_TYPES.map((type) => (
                  <span key={type} className="inline-flex items-center gap-1.5 capitalize">
                    <span className={cn("h-2 w-2 rounded-full", TYPE_STYLES[type])} />
                    {type}
                  </span>
                ))}
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-red-500" /> Missed
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Lock className="h-3 w-3" /> Locked commitment
                </span>
              </div>
            </CardContent>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  {selectedEvent ? "Task Details" : "Selected Task"}
                </CardTitle>
                <CardDescription>
                  {selectedEvent
                    ? formatDate(selectedEvent.event_date, {
                        weekday: "long",
                        day: "numeric",
                        month: "short",
                      })
                    : "Click any event on the calendar to inspect or edit it."}
                </CardDescription>
              </CardHeader>
              <CardContent>
                {selectedEvent ? (
                  <div className="space-y-3">
                    <div className="space-y-1">
                      <p
                        className={cn(
                          "text-sm font-semibold",
                          selectedEvent.completed && "text-muted-foreground line-through",
                        )}
                      >
                        {selectedEvent.title}
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        <Badge variant={TYPE_BADGE[selectedEvent.event_type]} className="capitalize">
                          {selectedEvent.event_type}
                        </Badge>
                        {selectedEvent.priority && (
                          <Badge variant="outline" className="capitalize">
                            {selectedEvent.priority} priority
                          </Badge>
                        )}
                        {selectedEvent.source === "ai_timetable" && (
                          <Badge variant="info">AI planned</Badge>
                        )}
                        {selectedEvent.status === "missed" && !selectedEvent.completed && (
                          <Badge variant="destructive">Missed</Badge>
                        )}
                        {selectedEvent.is_locked && (
                          <Badge variant="secondary">
                            <Lock className="mr-1 h-2.5 w-2.5" /> Locked
                          </Badge>
                        )}
                      </div>
                    </div>

                    <div className="space-y-1 text-xs text-muted-foreground">
                      {selectedEvent.start_time && (
                        <p className="inline-flex items-center gap-1.5">
                          <Clock className="h-3.5 w-3.5" />
                          {formatTime(selectedEvent.start_time)}
                          {selectedEvent.end_time ? ` – ${formatTime(selectedEvent.end_time)}` : ""}
                        </p>
                      )}
                      {selectedEvent.reminder_minutes !== null &&
                        selectedEvent.reminder_minutes !== undefined && (
                          <p className="flex items-center gap-1.5 text-primary">
                            <Bell className="h-3.5 w-3.5" />
                            {formatReminderLabel(selectedEvent.reminder_minutes)}
                          </p>
                        )}
                      {selectedEvent.skill && <p>Skill focus: {selectedEvent.skill}</p>}
                    </div>

                    {selectedEvent.description && (
                      <p className="rounded-lg border bg-muted/30 p-2.5 text-xs leading-relaxed text-muted-foreground">
                        {selectedEvent.description}
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <Button
                        size="sm"
                        variant={selectedEvent.completed ? "outline" : "default"}
                        onClick={() => void handleToggle(selectedEvent)}
                        disabled={busyId === selectedEvent.id}
                      >
                        {busyId === selectedEvent.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Check className="h-3.5 w-3.5" />
                        )}
                        {selectedEvent.completed ? "Reopen" : "Complete"}
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => openEdit(selectedEvent)}>
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        className="h-8 w-8 text-muted-foreground hover:text-destructive"
                        onClick={() => void handleDelete(selectedEvent)}
                        disabled={busyId === selectedEvent.id}
                        aria-label="Delete event"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed py-8 text-center">
                    <CalendarDays className="h-7 w-7 text-muted-foreground/50" />
                    <p className="text-xs text-muted-foreground">
                      Click a calendar slot to add a task, or click AI Timetable to auto-plan from
                      your roadmap.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Upcoming tasks</CardTitle>
                <CardDescription>Next scheduled items on your plan.</CardDescription>
              </CardHeader>
              <CardContent>
                {upcoming.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No upcoming tasks. Generate an AI timetable or add a study block.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {upcoming.map((event) => (
                      <li key={event.id}>
                        <button
                          type="button"
                          onClick={() => setSelectedEvent(event)}
                          className="flex w-full items-center gap-2 rounded-lg border p-2.5 text-left text-sm transition-colors hover:bg-accent"
                        >
                          <span
                            className={cn(
                              "h-2 w-2 shrink-0 rounded-full",
                              TYPE_STYLES[event.event_type],
                            )}
                          />
                          <span className="min-w-0 flex-1 truncate">{event.title}</span>
                          <span className="shrink-0 text-xs text-muted-foreground">
                            {formatDate(parseISO(event.event_date).toISOString(), {
                              day: "numeric",
                              month: "short",
                            })}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Event create/edit dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? "Edit task" : "Add task"}</DialogTitle>
            <DialogDescription>
              Conflicts with existing events are checked automatically on the backend.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="event-title">Title</Label>
              <Input
                id="event-title"
                value={form.title}
                onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                placeholder="e.g. FastAPI CRUD practice session"
                required
                maxLength={140}
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="event-date">Date</Label>
                <Input
                  id="event-date"
                  type="date"
                  value={form.event_date}
                  onChange={(e) => setForm((p) => ({ ...p, event_date: e.target.value }))}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-type">Type</Label>
                <Select
                  id="event-type"
                  value={form.event_type}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, event_type: e.target.value as CalendarEventType }))
                  }
                >
                  {EVENT_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t[0].toUpperCase() + t.slice(1)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-priority">Priority</Label>
                <Select
                  id="event-priority"
                  value={form.priority}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, priority: e.target.value as PriorityLevel }))
                  }
                >
                  {PRIORITIES.map((p) => (
                    <option key={p} value={p}>
                      {p[0].toUpperCase() + p.slice(1)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="event-start">Start time</Label>
                <Input
                  id="event-start"
                  type="time"
                  value={form.start_time}
                  onChange={(e) => setForm((p) => ({ ...p, start_time: e.target.value }))}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-end">End time</Label>
                <Input
                  id="event-end"
                  type="time"
                  value={form.end_time}
                  onChange={(e) => setForm((p) => ({ ...p, end_time: e.target.value }))}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="event-skill">Skill (optional)</Label>
                <Input
                  id="event-skill"
                  value={form.skill}
                  onChange={(e) => setForm((p) => ({ ...p, skill: e.target.value }))}
                  placeholder="e.g. FastAPI, SQL"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-reminder">Reminder</Label>
                <Select
                  id="event-reminder"
                  value={form.reminder_minutes}
                  onChange={(e) => setForm((p) => ({ ...p, reminder_minutes: e.target.value }))}
                >
                  {REMINDER_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="event-description">Notes</Label>
              <Textarea
                id="event-description"
                value={form.description}
                onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
                placeholder="Outcome or study links"
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={form.is_locked}
                onChange={(e) => setForm((p) => ({ ...p, is_locked: e.target.checked }))}
                className="rounded border-input"
              />
              Lock this commitment (never overwritten when regenerating AI timetables)
            </label>

            {formError && (
              <Alert variant="destructive">
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            )}

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                {editing ? "Save changes" : "Add task"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* AI Timetable Generator dialog */}
      <Dialog open={timetableOpen} onOpenChange={setTimetableOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" /> AI Timetable Generator
            </DialogTitle>
            <DialogDescription>
              Uses your learning roadmap, skill priorities, study preferences, and deadlines. Groq
              suggests priorities; backend validation prevents all overlaps.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="tt-start">Start date</Label>
                <Input
                  id="tt-start"
                  type="date"
                  value={ttStartDate}
                  onChange={(e) => setTtStartDate(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="tt-days">Horizon (days)</Label>
                <Input
                  id="tt-days"
                  type="number"
                  min={1}
                  max={28}
                  value={ttDays}
                  onChange={(e) => setTtDays(Math.max(1, Math.min(28, Number(e.target.value) || 7)))}
                />
              </div>
            </div>

            <div className="space-y-2 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={ttIncludeAi}
                  onChange={(e) => setTtIncludeAi(e.target.checked)}
                />
                Use Groq AI priority suggestions (falls back cleanly if unavailable)
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={ttRegenerate}
                  onChange={(e) => setTtRegenerate(e.target.checked)}
                />
                Replace unlocked AI-planned tasks in this range (preserves manual/locked events)
              </label>
            </div>

            {ttResult && (
              <div className="space-y-2 rounded-lg border bg-muted/30 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">
                    Scheduled {ttResult.created_events.length} session(s) (
                    {(ttResult.total_scheduled_minutes / 60).toFixed(1)}h)
                  </span>
                  <Badge variant={ttResult.mode === "ai" ? "info" : "secondary"}>
                    {ttResult.mode === "ai" ? "Groq AI" : "Deterministic"}
                  </Badge>
                </div>
                <p className="text-muted-foreground">{ttResult.strategy_summary}</p>
                <p className="text-muted-foreground">
                  Preserved {ttResult.preserved_existing_count} existing commitment(s) · Timezone:{" "}
                  {ttResult.timezone}
                </p>
                {ttResult.skipped_tasks.length > 0 && (
                  <p className="text-amber-600 dark:text-amber-400">
                    {ttResult.skipped_tasks.length} task(s) did not fit within your available window.
                  </p>
                )}
                {ttResult.warnings.map((w, i) => (
                  <p key={i} className="text-muted-foreground">
                    • {w}
                  </p>
                ))}
              </div>
            )}
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setTimetableOpen(false)}>
              Close
            </Button>
            <Button onClick={() => void handleGenerateTimetable()} disabled={ttGenerating}>
              {ttGenerating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Generating...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" /> Generate timetable
                </>
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Study Preferences dialog */}
      <Dialog open={prefsOpen} onOpenChange={setPrefsOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Study & Calendar Preferences</DialogTitle>
            <DialogDescription>
              Configure your timezone, available hours, session duration, and reminders.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSavePrefs} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-tz">Timezone</Label>
                <Select
                  id="pref-tz"
                  value={prefsDraft.timezone || "UTC"}
                  onChange={(e) => setPrefsDraft((p) => ({ ...p, timezone: e.target.value }))}
                >
                  {TIMEZONE_OPTIONS.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pref-reminder">Default reminder (min)</Label>
                <Input
                  id="pref-reminder"
                  type="number"
                  min={0}
                  max={10080}
                  value={prefsDraft.default_reminder_minutes ?? 30}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({
                      ...p,
                      default_reminder_minutes: Number(e.target.value) || 0,
                    }))
                  }
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-daily">Daily study hours</Label>
                <Input
                  id="pref-daily"
                  type="number"
                  step="0.5"
                  min={0.5}
                  max={16}
                  value={prefsDraft.daily_study_hours ?? 2}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({ ...p, daily_study_hours: Number(e.target.value) || 2 }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pref-weekly">Weekly study hours</Label>
                <Input
                  id="pref-weekly"
                  type="number"
                  min={1}
                  max={80}
                  value={prefsDraft.weekly_study_hours ?? 10}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({
                      ...p,
                      weekly_study_hours: Number(e.target.value) || 10,
                    }))
                  }
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-start">Preferred start</Label>
                <Input
                  id="pref-start"
                  type="time"
                  value={prefsDraft.preferred_start_time || "18:00"}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({ ...p, preferred_start_time: e.target.value }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pref-end">Preferred end</Label>
                <Input
                  id="pref-end"
                  type="time"
                  value={prefsDraft.preferred_end_time || "21:00"}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({ ...p, preferred_end_time: e.target.value }))
                  }
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-session">Session length (min)</Label>
                <Input
                  id="pref-session"
                  type="number"
                  min={15}
                  max={240}
                  value={prefsDraft.session_duration_minutes ?? 60}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({
                      ...p,
                      session_duration_minutes: Number(e.target.value) || 60,
                    }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pref-break">Break buffer (min)</Label>
                <Input
                  id="pref-break"
                  type="number"
                  min={0}
                  max={60}
                  value={prefsDraft.break_duration_minutes ?? 15}
                  onChange={(e) =>
                    setPrefsDraft((p) => ({
                      ...p,
                      break_duration_minutes: Number(e.target.value) || 0,
                    }))
                  }
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label>Preferred study days</Label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAY_OPTIONS.map((opt) => {
                  const active = (prefsDraft.preferred_study_days ?? []).includes(opt.code);
                  return (
                    <Button
                      key={opt.code}
                      type="button"
                      size="sm"
                      variant={active ? "default" : "outline"}
                      onClick={() => togglePrefDay(opt.code)}
                    >
                      {opt.label}
                    </Button>
                  );
                })}
              </div>
            </div>

            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={prefsDraft.in_app_notifications ?? true}
                onChange={(e) =>
                  setPrefsDraft((p) => ({ ...p, in_app_notifications: e.target.checked }))
                }
              />
              Enable in-app notifications for upcoming tasks, deadlines & milestones
            </label>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setPrefsOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={savingPrefs}>
                {savingPrefs ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                Save preferences
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
