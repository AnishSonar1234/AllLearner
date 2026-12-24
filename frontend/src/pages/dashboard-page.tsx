import * as React from "react";
import { ArrowRight, CalendarClock, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { PageHeader } from "@/components/page-header";
import { PageLoader } from "@/components/page-loader";
import { StatCard } from "@/components/stat-card";
import { PageError } from "@/components/state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { fetchDashboardSummary } from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { formatDate, formatTime, initials } from "@/lib/utils";
import { getUserDisplayName, useAuth } from "@/providers/auth-provider";
import { useProfile } from "@/providers/profile-provider";
import type { DashboardSummary } from "@/types";
import {
  BarChart3,
  Briefcase,
  CalendarDays,
  Clock,
  FileSearch,
  Map,
  Target,
} from "lucide-react";

function greeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

const QUICK_ACTIONS = [
  {
    title: "Analyze a resume",
    description: "Get an ATS score and concrete fixes.",
    href: "/app/resume",
    icon: FileSearch,
  },
  {
    title: "Review job matches",
    description: "See which roles fit your current skills.",
    href: "/app/jobs",
    icon: Target,
  },
  {
    title: "Plan your week",
    description: "Schedule interviews, learning and applications.",
    href: "/app/calendar",
    icon: CalendarDays,
  },
];

export function DashboardPage() {
  useDocumentTitle("Dashboard");
  const { user } = useAuth();
  const { profile } = useProfile();
  const [summary, setSummary] = React.useState<DashboardSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(await fetchDashboardSummary());
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  const name = profile?.full_name || getUserDisplayName(user) || "there";
  const firstName = name.split(" ")[0];

  if (loading) {
    return (
      <div>
        <PageHeader
          title={`${greeting()}, ${firstName}`}
          description="Pulling together your profile, resume score, roadmap and upcoming events."
        />
        <PageLoader label="Loading your dashboard" />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div>
        <PageHeader
          title={`${greeting()}, ${firstName}`}
          description="Your personal career workspace."
        />
        <PageError
          title="Dashboard unavailable"
          message={error ?? "We could not load your dashboard summary."}
          onRetry={() => void load()}
        />
      </div>
    );
  }

  const hasActivity = summary.activity.some((point) => point.total > 0);
  const hasTrend = summary.ats_trend.length > 0;
  const nextEvent = summary.calendar.next_event;
  const profileCompletion = summary.profile_completion;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${greeting()}, ${firstName}`}
        description={
          summary.target_role
            ? `You are working toward ${summary.target_role}. Here is where you stand today.`
            : "Here is where you stand today — add a target role in Settings to sharpen your plan."
        }
        action={
          <Button asChild>
            <Link to="/app/assistant">
              <Sparkles className="h-4 w-4" />
              Ask the assistant
            </Link>
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Resume compatibility"
          value={summary.resume.count ? `${summary.resume.latest_score}%` : "—"}
          description={
            summary.resume.count
              ? `Best ${summary.resume.best_score}% across ${summary.resume.count} analyse${summary.resume.count === 1 ? "" : "s"}`
              : "No resume analysed yet."
          }
          icon={FileSearch}
          tone="emerald"
          href="/app/resume"
        />
        <StatCard
          title="Recommended jobs"
          value={summary.jobs?.recommended_count ?? 0}
          description={
            summary.jobs?.top_match_score
              ? `Top match ${summary.jobs.top_match_score}% · ${summary.jobs.saved_count} saved`
              : "Browse matched roles."
          }
          icon={Target}
          tone="primary"
          href="/app/jobs"
        />
        <StatCard
          title="Applications"
          value={summary.applications?.total ?? 0}
          description={
            summary.applications
              ? `${summary.applications.interviewing} interviewing · ${summary.applications.selected} selected`
              : "Track your pipeline."
          }
          icon={Briefcase}
          tone="violet"
          href="/app/jobs"
        />
        <StatCard
          title="Skill completion"
          value={`${summary.skill_completion?.completion_pct ?? summary.roadmap.progress_pct}%`}
          description={
            summary.roadmap.active
              ? `${summary.roadmap.completed_tasks}/${summary.roadmap.total_tasks} roadmap tasks done`
              : `${summary.skills_tracked} skills tracked`
          }
          icon={Map}
          tone="amber"
          href="/app/skill-gap"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Learning hours"
          value={`${summary.learning?.total_hours ?? 0}h`}
          description={`${summary.learning?.this_week_hours ?? 0}h this week / ${summary.learning?.planned_this_week_hours ?? 0}h planned`}
          icon={Clock}
          tone="primary"
          href="/app/calendar"
        />
        <StatCard
          title="Interview progress"
          value={`${summary.applications?.interview_rate_pct ?? 0}%`}
          description={`${summary.applications?.upcoming_interviews ?? 0} upcoming interview(s)`}
          icon={BarChart3}
          tone="emerald"
          href="/app/jobs"
        />
        <StatCard
          title="Upcoming tasks"
          value={summary.calendar.upcoming_count}
          description={
            (summary.calendar.missed_count ?? 0) > 0
              ? `${summary.calendar.missed_count} missed task(s) need recovery`
              : nextEvent
                ? `Next: ${nextEvent.title}`
                : "Calendar is clear."
          }
          icon={CalendarDays}
          tone="amber"
          href="/app/calendar"
        />
        <StatCard
          title="Profile completion"
          value={`${profileCompletion}%`}
          description={
            profileCompletion >= 80
              ? "Ready for accurate matching."
              : "Add headline, target role & skills."
          }
          icon={BarChart3}
          tone="violet"
          href="/app/settings"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="flex h-full flex-col xl:col-span-2">
          <CardHeader className="flex-row items-start justify-between gap-3 space-y-0">
            <div className="space-y-1">
              <CardTitle>Weekly momentum</CardTitle>
              <CardDescription>
                Resumes, calendar events and roadmaps created over the last eight weeks.
              </CardDescription>
            </div>
            <Badge variant="secondary">8 weeks</Badge>
          </CardHeader>
          <CardContent>
            {hasActivity ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={summary.activity} margin={{ left: -20, right: 8, top: 8 }}>
                    <defs>
                      <linearGradient id="activityFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="hsl(243 75% 59%)" stopOpacity={0.4} />
                        <stop offset="100%" stopColor="hsl(243 75% 59%)" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} width={32} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid hsl(var(--border))",
                        background: "hsl(var(--popover))",
                        color: "hsl(var(--popover-foreground))",
                        fontSize: 12,
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="total"
                      name="Activity"
                      stroke="hsl(243 75% 59%)"
                      strokeWidth={2}
                      fill="url(#activityFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center">
                <BarChart3 className="h-8 w-8 text-muted-foreground/50" />
                <p className="text-sm font-medium">No activity recorded yet</p>
                <p className="max-w-sm text-xs text-muted-foreground">
                  Analyze a resume, generate a roadmap or add a calendar event to see momentum
                  build here.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="flex h-full flex-col">
          <CardHeader>
            <CardTitle>Recommended next steps</CardTitle>
            <CardDescription>Small actions that move you forward this week.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-3">
              {summary.recommendations.map((item, index) => (
                <li key={index} className="flex items-start gap-2.5 text-sm leading-relaxed">
                  <span className="mt-1.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[10px] font-semibold text-primary">
                    {index + 1}
                  </span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="flex h-full flex-col xl:col-span-2">
          <CardHeader>
            <CardTitle>Resume score trend</CardTitle>
            <CardDescription>How your ATS-style score has changed over time.</CardDescription>
          </CardHeader>
          <CardContent>
            {hasTrend ? (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={summary.ats_trend} margin={{ left: -20, right: 8, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
                    <YAxis domain={[0, 100]} tickLine={false} axisLine={false} fontSize={11} width={32} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 12,
                        border: "1px solid hsl(var(--border))",
                        background: "hsl(var(--popover))",
                        color: "hsl(var(--popover-foreground))",
                        fontSize: 12,
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="score"
                      name="ATS score"
                      stroke="hsl(160 84% 39%)"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-56 flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center">
                <FileSearch className="h-8 w-8 text-muted-foreground/50" />
                <p className="text-sm font-medium">Your first score starts the trend</p>
                <Button asChild size="sm" variant="outline" className="mt-2">
                  <Link to="/app/resume">Analyze a resume</Link>
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="flex h-full flex-col">
          <CardHeader className="flex-row items-center justify-between gap-3 space-y-0">
            <div className="min-w-0 space-y-1">
              <CardTitle>Up next</CardTitle>
              <CardDescription>From your calendar.</CardDescription>
            </div>
            <Button asChild size="sm" variant="ghost" className="shrink-0">
              <Link to="/app/calendar">
                Open <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            {nextEvent ? (
              <div className="space-y-3 rounded-xl border bg-muted/30 p-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  <CalendarClock className="h-3.5 w-3.5" />
                  {formatDate(nextEvent.event_date, { weekday: "long", day: "numeric", month: "short" })}
                </div>
                <div>
                  <p className="text-base font-semibold leading-snug">{nextEvent.title}</p>
                  {nextEvent.start_time && (
                    <p className="mt-0.5 text-sm text-muted-foreground">
                      {formatTime(nextEvent.start_time)}
                      {nextEvent.end_time ? ` – ${formatTime(nextEvent.end_time)}` : ""}
                    </p>
                  )}
                </div>
                <Badge variant="info" className="capitalize">
                  {nextEvent.event_type}
                </Badge>
              </div>
            ) : (
              <div className="space-y-3 rounded-xl border border-dashed p-4 text-center">
                <p className="text-sm font-medium">Nothing scheduled</p>
                <p className="text-xs text-muted-foreground">
                  Block 60 minutes for learning or an application this week.
                </p>
                <Button asChild size="sm" variant="outline">
                  <Link to="/app/calendar">Add an event</Link>
                </Button>
              </div>
            )}

            {(summary.calendar.upcoming_events?.length ?? 0) > 1 && (
              <ul className="mt-3 space-y-1.5">
                {summary.calendar.upcoming_events!.slice(1, 4).map((ev) => (
                  <li
                    key={ev.id}
                    className="flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs"
                  >
                    <span className="truncate font-medium">{ev.title}</span>
                    <span className="shrink-0 text-muted-foreground">
                      {formatDate(ev.event_date, { day: "numeric", month: "short" })}
                    </span>
                  </li>
                ))}
              </ul>
            )}

            <div className="mt-4 space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Skills in your profile</span>
                <span className="font-semibold">{summary.skills_tracked}</span>
              </div>
              <Progress value={Math.min(100, summary.skills_tracked * 8)} />
              <p className="text-xs text-muted-foreground">
                {summary.skills_tracked >= 10
                  ? "A healthy set for matching. Keep pruning irrelevant skills."
                  : "Add a few more skills to improve match accuracy."}
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {QUICK_ACTIONS.map((action) => (
          <Link
            key={action.href}
            to={action.href}
            className="group flex flex-col rounded-xl border bg-card p-5 shadow-soft transition-all hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-glow"
          >
            <div className="flex items-center justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <action.icon className="h-5 w-5" />
              </div>
              <ArrowRight className="h-4 w-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-primary" />
            </div>
            <p className="mt-3 text-sm font-semibold">{action.title}</p>
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
              {action.description}
            </p>
          </Link>
        ))}
      </div>

      <div className="flex items-center gap-3 rounded-xl border bg-muted/30 p-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 text-xs font-semibold text-white">
          {initials(profile?.full_name, profile?.email || user?.email)}
        </div>
        <p className="text-xs leading-relaxed text-muted-foreground">
          Guidance is educational and based on your inputs — it is not a guarantee of employment.
          Keep your profile current for the most useful recommendations.
        </p>
      </div>
    </div>
  );
}
