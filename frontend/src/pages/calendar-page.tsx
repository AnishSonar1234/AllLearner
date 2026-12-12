import * as React from "react";
import {
  addMonths,
  eachDayOfInterval,
  endOfMonth,
  endOfWeek,
  format,
  isSameDay,
  isSameMonth,
  isToday,
  parseISO,
  startOfMonth,
  startOfWeek,
  subMonths,
} from "date-fns";
import {
  Bell,
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Download,
  Loader2,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { EmptyState, PageError } from "@/components/state";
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
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import {
  createCalendarEvent,
  deleteCalendarEvent,
  exportCalendarIcs,
  fetchCalendarEvents,
  fetchCalendarReminders,
  updateCalendarEvent,
} from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn, formatDate, formatTime } from "@/lib/utils";
import type { CalendarEvent, CalendarEventType, CalendarReminderItem } from "@/types";

const EVENT_TYPES: CalendarEventType[] = [
  "learning",
  "interview",
  "application",
  "networking",
  "other",
];

const TYPE_STYLES: Record<CalendarEventType, string> = {
  learning: "bg-indigo-500",
  interview: "bg-emerald-500",
  application: "bg-amber-500",
  networking: "bg-fuchsia-500",
  other: "bg-slate-400",
};

const TYPE_BADGE: Record<CalendarEventType, "default" | "success" | "warning" | "info" | "secondary"> = {
  learning: "default",
  interview: "success",
  application: "warning",
  networking: "info",
  other: "secondary",
};

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface EventFormState {
  title: string;
  description: string;
  event_date: string;
  start_time: string;
  end_time: string;
  event_type: CalendarEventType;
  reminder_minutes: string;
}

const REMINDER_OPTIONS = [
  { value: "", label: "No reminder" },
  { value: "15", label: "15 minutes before" },
  { value: "30", label: "30 minutes before" },
  { value: "60", label: "1 hour before" },
  { value: "1440", label: "1 day before" },
];

function formatReminderLabel(minutes: number | null): string | null {
  if (minutes === null || minutes === undefined) return null;
  if (minutes === 0) return "At start";
  if (minutes >= 1440 && minutes % 1440 === 0) {
    const days = minutes / 1440;
    return `${days}d before`;
  }
  if (minutes >= 60 && minutes % 60 === 0) {
    const hours = minutes / 60;
    return `${hours}h before`;
  }
  return `${minutes}m before`;
}

function emptyForm(date: Date): EventFormState {
  return {
    title: "",
    description: "",
    event_date: format(date, "yyyy-MM-dd"),
    start_time: "",
    end_time: "",
    event_type: "learning",
    reminder_minutes: "",
  };
}

function eventsForDay(events: CalendarEvent[], day: Date): CalendarEvent[] {
  return events.filter((event) => isSameDay(parseISO(event.event_date), day));
}

export function CalendarPage() {
  useDocumentTitle("Calendar");
  const [cursor, setCursor] = React.useState(() => startOfMonth(new Date()));
  const [selectedDate, setSelectedDate] = React.useState(() => new Date());
  const [events, setEvents] = React.useState<CalendarEvent[]>([]);
  const [reminders, setReminders] = React.useState<CalendarReminderItem[]>([]);
  const [exporting, setExporting] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [dialogOpen, setDialogOpen] = React.useState(false);
  const [editing, setEditing] = React.useState<CalendarEvent | null>(null);
  const [form, setForm] = React.useState<EventFormState>(() => emptyForm(new Date()));
  const [saving, setSaving] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);

  const gridStart = startOfWeek(startOfMonth(cursor), { weekStartsOn: 1 });
  const gridEnd = endOfWeek(endOfMonth(cursor), { weekStartsOn: 1 });
  const days = eachDayOfInterval({ start: gridStart, end: gridEnd });

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [eventsResponse, remindersResponse] = await Promise.all([
        fetchCalendarEvents(
          format(gridStart, "yyyy-MM-dd"),
          format(gridEnd, "yyyy-MM-dd"),
        ),
        fetchCalendarReminders(168).catch(() => ({ items: [], total: 0 })),
      ]);
      setEvents(eventsResponse.items);
      setReminders(remindersResponse.items);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [gridStart, gridEnd]);

  React.useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursor]);

  const openCreate = (date?: Date) => {
    setEditing(null);
    setForm(emptyForm(date ?? selectedDate));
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
      reminder_minutes:
        event.reminder_minutes !== null && event.reminder_minutes !== undefined
          ? String(event.reminder_minutes)
          : "",
    });
    setFormError(null);
    setDialogOpen(true);
  };

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!form.title.trim()) {
      setFormError("Give the event a title.");
      return;
    }
    if (form.start_time && form.end_time && form.end_time < form.start_time) {
      setFormError("End time must be after the start time.");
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
      reminder_minutes: form.reminder_minutes ? Number(form.reminder_minutes) : null,
    };

    try {
      if (editing) {
        await updateCalendarEvent(editing.id, payload);
        toast.success("Event updated");
      } else {
        await createCalendarEvent(payload);
        toast.success("Event added");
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
      toast.success("Event deleted");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const selectedEvents = eventsForDay(events, selectedDate);
  const today = new Date();
  const upcoming = events
    .filter((event) => {
      const parsed = parseISO(event.event_date);
      return parsed >= new Date(today.getFullYear(), today.getMonth(), today.getDate());
    })
    .slice(0, 5);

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

  return (
    <div className="space-y-6">
      <PageHeader
        title="Calendar"
        description="Schedule learning blocks, application deadlines, interviews and networking — then keep the habit."
        action={
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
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
            <Button onClick={() => openCreate()}>
              <Plus className="h-4 w-4" /> Add event
            </Button>
          </div>
        }
      />

      {reminders.length > 0 && (
        <Alert>
          <Bell className="h-4 w-4 text-primary" />
          <AlertTitle>Upcoming reminders ({reminders.length})</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center gap-2 pt-1">
            {reminders.slice(0, 3).map((item) => (
              <Badge key={item.event.id} variant={item.due ? "warning" : "secondary"}>
                {item.event.title} · {formatDate(item.event.event_date, { day: "numeric", month: "short" })}
                {item.due ? " (due now)" : ""}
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
        <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0 border-b">
              <div>
                <CardTitle className="text-xl">{format(cursor, "MMMM yyyy")}</CardTitle>
                <CardDescription>Click any day to see or add events.</CardDescription>
              </div>
              <div className="flex items-center gap-1">
                <Button
                  variant="outline"
                  size="icon"
                  onClick={() => setCursor((value) => subMonths(value, 1))}
                  aria-label="Previous month"
                >
                  <ChevronLeft className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const now = new Date();
                    setCursor(startOfMonth(now));
                    setSelectedDate(now);
                  }}
                >
                  Today
                </Button>
                <Button
                  variant="outline"
                  size="icon"
                  onClick={() => setCursor((value) => addMonths(value, 1))}
                  aria-label="Next month"
                >
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="p-3 sm:p-4">
              <div className="grid grid-cols-7 gap-1 pb-2">
                {WEEKDAYS.map((day) => (
                  <div
                    key={day}
                    className="py-1 text-center text-[11px] font-semibold uppercase tracking-wide text-muted-foreground"
                  >
                    {day}
                  </div>
                ))}
              </div>

              {loading ? (
                <div className="grid grid-cols-7 gap-1">
                  {Array.from({ length: 42 }).map((_, index) => (
                    <Skeleton key={index} className="h-20 rounded-lg sm:h-24" />
                  ))}
                </div>
              ) : (
                <div className="grid grid-cols-7 gap-1">
                  {days.map((day) => {
                    const dayEvents = eventsForDay(events, day);
                    const inMonth = isSameMonth(day, cursor);
                    const selected = isSameDay(day, selectedDate);
                    const currentDay = isToday(day);
                    return (
                      <button
                        key={day.toISOString()}
                        type="button"
                        onClick={() => setSelectedDate(day)}
                        onDoubleClick={() => openCreate(day)}
                        className={cn(
                          "flex min-h-[74px] flex-col rounded-lg border p-1.5 text-left transition-colors sm:min-h-[96px]",
                          inMonth ? "bg-background" : "bg-muted/30 text-muted-foreground",
                          selected
                            ? "border-primary/60 ring-1 ring-primary/40"
                            : "hover:border-primary/30 hover:bg-accent/40",
                        )}
                        aria-label={format(day, "EEEE, d MMMM yyyy")}
                      >
                        <span
                          className={cn(
                            "flex h-6 w-6 items-center justify-center rounded-full text-xs font-medium",
                            currentDay && "bg-primary text-primary-foreground",
                            !currentDay && selected && "bg-primary/10 text-primary",
                          )}
                        >
                          {format(day, "d")}
                        </span>

                        <div className="mt-1 hidden space-y-0.5 sm:block">
                          {dayEvents.slice(0, 2).map((event) => (
                            <div
                              key={event.id}
                              className={cn(
                                "flex items-center gap-1 truncate rounded px-1 py-0.5 text-[10px]",
                                event.completed
                                  ? "bg-muted text-muted-foreground line-through"
                                  : "bg-primary/10 text-primary",
                              )}
                            >
                              <span
                                className={cn(
                                  "h-1.5 w-1.5 shrink-0 rounded-full",
                                  TYPE_STYLES[event.event_type],
                                )}
                              />
                              <span className="truncate">{event.title}</span>
                            </div>
                          ))}
                          {dayEvents.length > 2 && (
                            <p className="pl-1 text-[10px] text-muted-foreground">
                              +{dayEvents.length - 2} more
                            </p>
                          )}
                        </div>

                        {dayEvents.length > 0 && (
                          <div className="mt-auto flex gap-0.5 pt-1 sm:hidden">
                            {dayEvents.slice(0, 3).map((event) => (
                              <span
                                key={event.id}
                                className={cn("h-1.5 w-1.5 rounded-full", TYPE_STYLES[event.event_type])}
                              />
                            ))}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="mt-3 flex flex-wrap gap-3 border-t pt-3 text-xs text-muted-foreground">
                {EVENT_TYPES.map((type) => (
                  <span key={type} className="inline-flex items-center gap-1.5 capitalize">
                    <span className={cn("h-2 w-2 rounded-full", TYPE_STYLES[type])} />
                    {type}
                  </span>
                ))}
              </div>
            </CardContent>
          </Card>

          <div className="space-y-4">
            <Card>
              <CardHeader className="flex-row items-start justify-between space-y-0">
                <div className="space-y-1">
                  <CardTitle className="text-base">
                    {format(selectedDate, "EEEE, d MMM")}
                  </CardTitle>
                  <CardDescription>{selectedEvents.length} event(s)</CardDescription>
                </div>
                <Button size="sm" variant="outline" onClick={() => openCreate(selectedDate)}>
                  <Plus className="h-3.5 w-3.5" /> Add
                </Button>
              </CardHeader>
              <CardContent>
                {selectedEvents.length === 0 ? (
                  <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed py-8 text-center">
                    <CalendarDays className="h-7 w-7 text-muted-foreground/50" />
                    <p className="text-sm font-medium">Nothing scheduled</p>
                    <p className="max-w-[15rem] text-xs text-muted-foreground">
                      Block time for learning, applications or interview prep.
                    </p>
                  </div>
                ) : (
                  <ul className="space-y-2">
                    {selectedEvents.map((event) => (
                      <li
                        key={event.id}
                        className={cn(
                          "rounded-xl border p-3",
                          event.completed && "bg-muted/40",
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0 space-y-1">
                            <p
                              className={cn(
                                "text-sm font-medium leading-snug",
                                event.completed && "text-muted-foreground line-through",
                              )}
                            >
                              {event.title}
                            </p>
                            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                              <Badge
                                variant={TYPE_BADGE[event.event_type]}
                                className="capitalize"
                              >
                                {event.event_type}
                              </Badge>
                              {event.start_time && (
                                <span className="inline-flex items-center gap-1">
                                  <Clock className="h-3 w-3" />
                                  {formatTime(event.start_time)}
                                  {event.end_time ? ` – ${formatTime(event.end_time)}` : ""}
                                </span>
                              )}
                              {event.reminder_minutes !== null && event.reminder_minutes !== undefined && (
                                <span className="inline-flex items-center gap-1 text-primary">
                                  <Bell className="h-3 w-3" />
                                  {formatReminderLabel(event.reminder_minutes)}
                                </span>
                              )}
                            </div>
                            {event.description && (
                              <p className="text-xs leading-relaxed text-muted-foreground">
                                {event.description}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="mt-2 flex items-center gap-1">
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2 text-xs"
                            onClick={() => void handleToggle(event)}
                            disabled={busyId === event.id}
                          >
                            {busyId === event.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Check className="h-3.5 w-3.5" />
                            )}
                            {event.completed ? "Reopen" : "Complete"}
                          </Button>
                          <Button
                            size="icon"
                            variant="ghost"
                            className="h-7 w-7 text-muted-foreground"
                            onClick={() => openEdit(event)}
                            aria-label="Edit event"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            size="icon"
                            variant="ghost"
                            className="h-7 w-7 text-muted-foreground hover:text-destructive"
                            onClick={() => void handleDelete(event)}
                            disabled={busyId === event.id}
                            aria-label="Delete event"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Upcoming</CardTitle>
                <CardDescription>The next five events on your calendar.</CardDescription>
              </CardHeader>
              <CardContent>
                {upcoming.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    No upcoming events. Add one to keep momentum.
                  </p>
                ) : (
                  <ul className="space-y-2">
                    {upcoming.map((event) => (
                      <li key={event.id}>
                        <button
                          type="button"
                          onClick={() => {
                            const day = parseISO(event.event_date);
                            setSelectedDate(day);
                            setCursor(startOfMonth(day));
                          }}
                          className="flex w-full items-center gap-2 rounded-lg border p-2.5 text-left text-sm transition-colors hover:bg-accent"
                        >
                          <span
                            className={cn("h-2 w-2 shrink-0 rounded-full", TYPE_STYLES[event.event_type])}
                          />
                          <span className="min-w-0 flex-1 truncate">{event.title}</span>
                          <span className="shrink-0 text-xs text-muted-foreground">
                            {formatDate(event.event_date, { day: "numeric", month: "short" })}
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

      {!error && events.length === 0 && !loading && (
        <EmptyState
          icon={CalendarDays}
          title="Your calendar is empty"
          description="Start with two small commitments this week: one learning block and one application or outreach session."
          action={
            <Button onClick={() => openCreate()}>
              <Plus className="h-4 w-4" /> Add your first event
            </Button>
          }
        />
      )}

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editing ? "Edit event" : "Add event"}</DialogTitle>
            <DialogDescription>
              {editing
                ? "Update the details for this calendar entry."
                : "Give this block a clear outcome so future-you knows why it exists."}
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSave} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="event-title">Title</Label>
              <Input
                id="event-title"
                value={form.title}
                onChange={(event) => setForm((prev) => ({ ...prev, title: event.target.value }))}
                placeholder="e.g. Practice 3 STAR interview answers"
                required
                maxLength={140}
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="event-date">Date</Label>
                <Input
                  id="event-date"
                  type="date"
                  value={form.event_date}
                  onChange={(event) =>
                    setForm((prev) => ({ ...prev, event_date: event.target.value }))
                  }
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-type">Type</Label>
                <Select
                  id="event-type"
                  value={form.event_type}
                  onChange={(event) =>
                    setForm((prev) => ({
                      ...prev,
                      event_type: event.target.value as CalendarEventType,
                    }))
                  }
                >
                  {EVENT_TYPES.map((type) => (
                    <option key={type} value={type} className="capitalize">
                      {type[0].toUpperCase() + type.slice(1)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="event-start">Start time (optional)</Label>
                <Input
                  id="event-start"
                  type="time"
                  value={form.start_time}
                  onChange={(event) =>
                    setForm((prev) => ({ ...prev, start_time: event.target.value }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="event-end">End time (optional)</Label>
                <Input
                  id="event-end"
                  type="time"
                  value={form.end_time}
                  onChange={(event) =>
                    setForm((prev) => ({ ...prev, end_time: event.target.value }))
                  }
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="event-reminder">Reminder (optional)</Label>
              <Select
                id="event-reminder"
                value={form.reminder_minutes}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, reminder_minutes: event.target.value }))
                }
              >
                {REMINDER_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="event-description">Notes (optional)</Label>
              <Textarea
                id="event-description"
                value={form.description}
                onChange={(event) =>
                  setForm((prev) => ({ ...prev, description: event.target.value }))
                }
                placeholder="What does done look like?"
                maxLength={2000}
              />
            </div>

            {formError && (
              <Alert variant="destructive">
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            )}

            {editing?.completed && (
              <p className="text-xs text-muted-foreground">
                This event is marked complete. Saving keeps that status.
              </p>
            )}

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Saving...
                  </>
                ) : editing ? (
                  "Save changes"
                ) : (
                  "Add event"
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
