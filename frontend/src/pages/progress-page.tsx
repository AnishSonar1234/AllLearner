import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  BarChart3,
  CalendarClock,
  FileSearch,
  Map,
  Settings,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";

import { PageHeader } from "@/components/page-header";
import { PageLoader } from "@/components/page-loader";
import { ScoreRing } from "@/components/score-ring";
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
import { formatDate } from "@/lib/utils";
import type { DashboardSummary } from "@/types";

const COLORS = {
  resumes: "hsl(243 75% 59%)",
  events: "hsl(160 84% 39%)",
  roadmaps: "hsl(38 92% 50%)",
};

const tooltipStyle = {
  borderRadius: 12,
  border: "1px solid hsl(var(--border))",
  background: "hsl(var(--popover))",
  color: "hsl(var(--popover-foreground))",
  fontSize: 12,
};

export function ProgressPage() {
  useDocumentTitle("Progress Analytics");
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

  if (loading) {
    return (
      <div>
        <PageHeader
          title="Progress Analytics"
          description="Track resume improvement, roadmap completion and the consistency behind your search."
        />
        <PageLoader label="Loading your analytics" />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div>
        <PageHeader
          title="Progress Analytics"
          description="Track resume improvement, roadmap completion and the consistency behind your search."
        />
        <PageError
          title="Analytics unavailable"
          message={error ?? "We could not load your summary."}
          onRetry={() => void load()}
        />
      </div>
    );
  }

  const hasTrend = summary.ats_trend.length > 0;
  const hasActivity = summary.activity.some((point) => point.total > 0);
  const maxSkillCount = Math.max(1, ...summary.skill_breakdown.map((item) => item.count));
  const hasAnyData =
    summary.resume.count > 0 ||
    summary.roadmap.total_tasks > 0 ||
    summary.skills_tracked > 0 ||
    summary.calendar.upcoming_count > 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Progress Analytics"
        description="Track resume improvement, roadmap completion and the consistency behind your search."
        action={
          <div className="flex gap-2">
            <Button variant="outline" asChild>
              <Link to="/app/settings">
                <Settings className="h-4 w-4" /> Profile
              </Link>
            </Button>
            <Button asChild>
              <Link to="/app/calendar">
                <CalendarClock className="h-4 w-4" /> Plan the week
              </Link>
            </Button>
          </div>
        }
      />

      {!hasAnyData ? (
        <Card className="border-dashed">
          <CardContent className="flex flex-col items-center gap-4 px-6 py-14 text-center">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <TrendingUp className="h-7 w-7" />
            </div>
            <div className="space-y-1">
              <h3 className="text-lg font-semibold">Your analytics start with one action</h3>
              <p className="mx-auto max-w-md text-sm leading-relaxed text-muted-foreground">
                Analyze a resume, generate a roadmap or schedule an event. Progress charts will
                fill in as you work through your plan.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              <Button asChild>
                <Link to="/app/resume">Analyze a resume</Link>
              </Button>
              <Button asChild variant="outline">
                <Link to="/app/roadmap">Generate a roadmap</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Resume analyses"
          value={summary.resume.count}
          description={
            summary.resume.latest_at
              ? `Latest ${formatDate(summary.resume.latest_at)}`
              : "No analyses yet."
          }
          icon={FileSearch}
          tone="primary"
          href="/app/resume"
        />
        <StatCard
          title="Latest ATS score"
          value={summary.resume.count ? `${summary.resume.latest_score}` : "—"}
          description={
            summary.resume.count
              ? `Best score ${summary.resume.best_score}/100`
              : "Upload a resume to begin."
          }
          icon={TrendingUp}
          tone="emerald"
          href="/app/resume"
        />
        <StatCard
          title="Roadmap completion"
          value={summary.roadmap.active ? `${summary.roadmap.progress_pct}%` : "—"}
          description={
            summary.roadmap.active
              ? `${summary.roadmap.completed_tasks}/${summary.roadmap.total_tasks} tasks`
              : "No active roadmap."
          }
          icon={Map}
          tone="violet"
          href="/app/roadmap"
        />
        <StatCard
          title="Upcoming events"
          value={summary.calendar.upcoming_count}
          description={
            summary.calendar.next_event
              ? `Next: ${summary.calendar.next_event.title}`
              : "Nothing scheduled."
          }
          icon={CalendarClock}
          tone="amber"
          href="/app/calendar"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Resume score over time</CardTitle>
            <CardDescription>
              Each point is a saved analysis. Aim for steady gains, not one perfect rewrite.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {hasTrend ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={summary.ats_trend} margin={{ left: -20, right: 8, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
                    <YAxis domain={[0, 100]} tickLine={false} axisLine={false} fontSize={11} width={32} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Line
                      type="monotone"
                      dataKey="score"
                      name="ATS score"
                      stroke="hsl(160 84% 39%)"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                      activeDot={{ r: 5 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center">
                <FileSearch className="h-8 w-8 text-muted-foreground/50" />
                <p className="text-sm font-medium">No resume trend yet</p>
                <p className="max-w-sm text-xs text-muted-foreground">
                  Analyse your resume to establish a baseline, then iterate.
                </p>
                <Button asChild size="sm" variant="outline" className="mt-1">
                  <Link to="/app/resume">Analyze a resume</Link>
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="items-center text-center">
            <CardTitle className="text-base">Profile completion</CardTitle>
            <CardDescription>Complete profiles produce better matches.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col items-center gap-4">
            <ScoreRing
              score={summary.profile_completion}
              size={132}
              label="Profile completion"
            />
            <div className="w-full space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">Skills tracked</span>
                <span className="font-semibold">{summary.skills_tracked}</span>
              </div>
              <Progress value={Math.min(100, summary.skills_tracked * 8)} />
            </div>
            <Button asChild variant="outline" size="sm" className="w-full">
              <Link to="/app/settings">Improve profile</Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Applications"
          value={summary.applications?.total ?? 0}
          description={
            summary.applications
              ? `${summary.applications.applied} applied · ${summary.applications.interviewing} interviewing`
              : "No applications tracked."
          }
          icon={Target}
          tone="primary"
          href="/app/jobs"
        />
        <StatCard
          title="Learning hours"
          value={`${summary.learning?.total_hours ?? 0}h`}
          description={`${summary.learning?.completed_sessions ?? 0} completed · ${summary.learning?.missed_sessions ?? 0} missed`}
          icon={CalendarClock}
          tone="emerald"
          href="/app/calendar"
        />
        <StatCard
          title="Recommended jobs"
          value={summary.jobs?.recommended_count ?? 0}
          description={
            summary.jobs?.avg_match_score
              ? `Avg match ${summary.jobs.avg_match_score}% · Top ${summary.jobs.top_match_score}%`
              : "Browse matched jobs."
          }
          icon={BarChart3}
          tone="violet"
          href="/app/jobs"
        />
        <StatCard
          title="Skill completion"
          value={`${summary.skill_completion?.completion_pct ?? summary.roadmap.progress_pct}%`}
          description={
            summary.skill_completion
              ? `${summary.skill_completion.strong_skills} strong · ${summary.skill_completion.missing_skills} missing`
              : "Assess your skills."
          }
          icon={TrendingUp}
          tone="amber"
          href="/app/skill-gap"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Weekly productivity</CardTitle>
            <CardDescription>Completed tasks and learning hours over the last six weeks.</CardDescription>
          </CardHeader>
          <CardContent>
            {summary.weekly_productivity?.some((p) => p.completed_tasks > 0 || p.learning_hours > 0) ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.weekly_productivity} margin={{ left: -20, right: 8, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} width={32} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="completed_tasks" name="Completed tasks" fill={COLORS.events} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="learning_hours" name="Learning hours" fill={COLORS.resumes} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center">
                <TrendingUp className="h-8 w-8 text-muted-foreground/50" />
                <p className="text-sm font-medium">No completed sessions yet</p>
                <p className="max-w-sm text-xs text-muted-foreground">
                  Complete calendar tasks or roadmap topics to build your productivity trend.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Interview funnel</CardTitle>
            <CardDescription>Real-time status breakdown from your application tracker.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { label: "Saved", value: summary.applications?.saved ?? 0 },
              { label: "Applied", value: summary.applications?.applied ?? 0 },
              { label: "Interviewing", value: summary.applications?.interviewing ?? 0 },
              { label: "Selected", value: summary.applications?.selected ?? 0 },
              { label: "Rejected", value: summary.applications?.rejected ?? 0 },
            ].map((stage) => {
              const total = Math.max(1, summary.applications?.total ?? 1);
              return (
                <div key={stage.label} className="space-y-1">
                  <div className="flex items-center justify-between text-sm">
                    <span>{stage.label}</span>
                    <span className="font-semibold">{stage.value}</span>
                  </div>
                  <Progress value={(stage.value / total) * 100} />
                </div>
              );
            })}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Activity by week</CardTitle>
            <CardDescription>Resumes, events and roadmaps over the last eight weeks.</CardDescription>
          </CardHeader>
          <CardContent>
            {hasActivity ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.activity} margin={{ left: -20, right: 8, top: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" className="stroke-border" vertical={false} />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={11} width={32} />
                    <Tooltip contentStyle={tooltipStyle} />
                    <Legend iconType="circle" wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="resumes" name="Resumes" stackId="a" fill={COLORS.resumes} radius={[0, 0, 0, 0]} />
                    <Bar dataKey="events" name="Events" stackId="a" fill={COLORS.events} />
                    <Bar dataKey="roadmaps" name="Roadmaps" stackId="a" fill={COLORS.roadmaps} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center gap-2 rounded-lg border border-dashed text-center">
                <BarChart3 className="h-8 w-8 text-muted-foreground/50" />
                <p className="text-sm font-medium">No activity in this window</p>
                <p className="max-w-sm text-xs text-muted-foreground">
                  Add a calendar event or update your roadmap to start the graph.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Skill mix</CardTitle>
            <CardDescription>How your skills map to career categories.</CardDescription>
          </CardHeader>
          <CardContent>
            {summary.skill_breakdown.length ? (
              <ul className="space-y-3">
                {summary.skill_breakdown.map((item) => (
                  <li key={item.category} className="space-y-1.5">
                    <div className="flex items-center justify-between text-sm">
                      <span>{item.category}</span>
                      <span className="font-medium">{item.count}</span>
                    </div>
                    <Progress value={(item.count / maxSkillCount) * 100} />
                  </li>
                ))}
              </ul>
            ) : (
              <div className="flex flex-col items-center gap-2 py-8 text-center">
                <Target className="h-7 w-7 text-muted-foreground/50" />
                <p className="text-sm font-medium">No skills to chart yet</p>
                <p className="text-xs text-muted-foreground">
                  Add skills in Settings, then explore the Skill Gap page.
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-primary" /> Recommendations
            </CardTitle>
            <CardDescription>Generated from your current profile and activity.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2.5">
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

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Current target</CardTitle>
            <CardDescription>What all of this is building toward.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-xl border bg-muted/30 p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-semibold">
                  {summary.target_role || "No target role set"}
                </p>
                <Badge variant={summary.roadmap.active ? "success" : "secondary"}>
                  {summary.roadmap.active ? "Active plan" : "No plan"}
                </Badge>
              </div>
              {summary.roadmap.active ? (
                <div className="mt-3 space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-muted-foreground">
                    <span>Roadmap progress</span>
                    <span>{summary.roadmap.progress_pct}%</span>
                  </div>
                  <Progress value={summary.roadmap.progress_pct} />
                </div>
              ) : (
                <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                  Generate a roadmap to turn your target role into weekly tasks.
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <Button asChild variant="outline" size="sm">
                <Link to="/app/skill-gap">
                  <Target className="h-3.5 w-3.5" /> Skill gaps
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link to="/app/assistant">
                  <Sparkles className="h-3.5 w-3.5" /> Assistant
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link to="/app/jobs">
                  <BarChart3 className="h-3.5 w-3.5" /> Job matches
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link to="/app/roadmap">
                  <Map className="h-3.5 w-3.5" /> Roadmap
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
