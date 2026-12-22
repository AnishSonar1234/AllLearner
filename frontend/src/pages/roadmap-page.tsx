import * as React from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  Clock,
  FolderGit2,
  GraduationCap,
  Loader2,
  Map,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Target,
  Trash2,
  Youtube,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { PageLoader } from "@/components/page-loader";
import { EmptyState } from "@/components/state";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import {
  deleteLearningRoadmap,
  fetchContextJobs,
  fetchLatestLearningRoadmap,
  fetchLearningRoadmaps,
  fetchPlannerCourses,
  fetchRoles,
  generateLearningRoadmap,
  regenerateLearningRoadmap,
  updatePlannerTopic,
} from "@/lib/career-api";
import { cn, formatDate, splitSkills } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type {
  ContextJobOption,
  CourseResourceType,
  LearningRoadmap,
  PlannerCourse,
  PriorityLevel,
} from "@/types";

const CAREER_PRIORITIES = [
  { id: "job_readiness", label: "Job readiness" },
  { id: "portfolio_projects", label: "Portfolio projects" },
  { id: "interview_prep", label: "Interview prep" },
  { id: "fundamentals", label: "Strong fundamentals" },
];

const RESOURCE_LABEL: Record<CourseResourceType, string> = {
  docs: "Official Docs",
  course: "Free Course",
  youtube: "YouTube",
  tutorial: "Tutorial",
  project: "Project",
};

const PRIORITY_BADGE: Record<PriorityLevel, "destructive" | "warning" | "secondary"> = {
  high: "destructive",
  medium: "warning",
  low: "secondary",
};

function CourseCard({ course }: { course: PlannerCourse }) {
  const Icon =
    course.resource_type === "youtube"
      ? Youtube
      : course.resource_type === "course"
        ? GraduationCap
        : course.resource_type === "project"
          ? FolderGit2
          : BookOpen;

  return (
    <a
      href={course.url}
      target="_blank"
      rel="noreferrer noopener"
      className="group flex h-full flex-col justify-between rounded-xl border bg-background p-3.5 transition-colors hover:border-primary/40 hover:bg-accent/30"
    >
      <div className="space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <Badge variant="outline" className="gap-1 text-[10px]">
            <Icon className="h-3 w-3" />
            {RESOURCE_LABEL[course.resource_type]}
          </Badge>
          <span className="text-[10px] font-medium text-muted-foreground">
            {course.difficulty} · {course.estimated_hours}h
          </span>
        </div>
        <p className="text-xs font-semibold leading-snug group-hover:text-primary">
          {course.title}
        </p>
        <p className="text-[11px] text-muted-foreground">{course.provider}</p>
        {course.description && (
          <p className="line-clamp-2 text-[11px] leading-relaxed text-muted-foreground">
            {course.description}
          </p>
        )}
      </div>
      <div className="mt-2.5 flex items-center justify-between text-[11px]">
        <span className="font-medium text-emerald-600 dark:text-emerald-400">
          {course.verified ? "Verified link" : "Resource"}
        </span>
        <span className="inline-flex items-center gap-0.5 text-muted-foreground group-hover:text-primary">
          Open <ArrowUpRight className="h-3 w-3" />
        </span>
      </div>
    </a>
  );
}

export function RoadmapPage() {
  useDocumentTitle("Learning Roadmap");
  const { profile } = useProfile();
  const [searchParams] = useSearchParams();

  const [active, setActive] = React.useState<LearningRoadmap | null>(null);
  const [list, setList] = React.useState<LearningRoadmap[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const [roleOptions, setRoleOptions] = React.useState<string[]>([]);
  const [contextJobs, setContextJobs] = React.useState<ContextJobOption[]>([]);
  const [targetRole, setTargetRole] = React.useState("");
  const [targetJobId, setTargetJobId] = React.useState("");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [hours, setHours] = React.useState(6);
  const [durationWeeks, setDurationWeeks] = React.useState(6);
  const [priorities, setPriorities] = React.useState<string[]>(["job_readiness", "portfolio_projects"]);
  const [includeAi, setIncludeAi] = React.useState(true);
  const [generating, setGenerating] = React.useState(false);
  const [regenerating, setRegenerating] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const [togglingTopic, setTogglingTopic] = React.useState<string | null>(null);
  const [deleting, setDeleting] = React.useState(false);
  const [dynamicTips, setDynamicTips] = React.useState<string[]>([]);
  const [remainingGaps, setRemainingGaps] = React.useState<string[]>([]);

  // Verified Courses Explorer tab state
  const [catalogCourses, setCatalogCourses] = React.useState<PlannerCourse[]>([]);
  const [coursesLoading, setCoursesLoading] = React.useState(false);
  const [courseQuery, setCourseQuery] = React.useState("");
  const [courseTypeFilter, setCourseTypeFilter] = React.useState("");

  const initialized = React.useRef(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [latest, listed] = await Promise.all([
        fetchLatestLearningRoadmap(),
        fetchLearningRoadmaps(),
      ]);
      setActive(latest);
      setList(listed.items);
      if (latest) {
        setTargetRole((curr) => curr || latest.target_role);
        setDynamicTips(latest.ai_analysis.contextual_recommendations ?? []);
      }
    } catch (err) {
      setLoadError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadCourses = React.useCallback(async (q?: string, rtype?: string) => {
    setCoursesLoading(true);
    try {
      const res = await fetchPlannerCourses({
        q: q || undefined,
        resource_type: rtype || undefined,
        limit: 48,
      });
      setCatalogCourses(res.items);
    } catch {
      /* Course catalog is optional when offline. */
    } finally {
      setCoursesLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
    void loadCourses();
    fetchRoles()
      .then((res) => setRoleOptions(res.roles.map((r) => r.name)))
      .catch(() => {});
    fetchContextJobs()
      .then((res) => setContextJobs(res.items))
      .catch(() => {});
  }, [load, loadCourses]);

  React.useEffect(() => {
    if (initialized.current) return;
    const paramRole = searchParams.get("role");
    const paramJobId = searchParams.get("jobId");
    if (paramRole || paramJobId || profile) {
      initialized.current = true;
      setTargetRole((curr) => paramRole || curr || profile?.target_role || "");
      if (paramJobId) setTargetJobId(paramJobId);
      setSkillsInput((curr) => curr || profile?.skills.join(", ") || "");
    }
  }, [profile, searchParams]);

  const togglePriority = (id: string) => {
    setPriorities((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleGenerate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!targetRole.trim()) {
      setFormError("Enter or choose a target role.");
      return;
    }
    setGenerating(true);
    setFormError(null);
    try {
      const created = await generateLearningRoadmap({
        target_role: targetRole.trim(),
        target_job_id: targetJobId || null,
        current_skills: splitSkills(skillsInput),
        hours_per_week: hours,
        duration_weeks: durationWeeks,
        career_priorities: priorities,
        include_ai: includeAi,
      });
      setActive(created);
      setList((items) => [created, ...items.map((it) => ({ ...it, is_active: false }))]);
      setDynamicTips(created.ai_analysis.contextual_recommendations ?? []);
      setRemainingGaps([]);
      toast.success("Personalized roadmap created and saved");
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerate = async () => {
    if (!active) return;
    setRegenerating(true);
    try {
      const next = await regenerateLearningRoadmap(active.id, {
        hours_per_week: hours,
        duration_weeks: durationWeeks,
        career_priorities: priorities,
        include_ai: includeAi,
      });
      setActive(next);
      setList((items) => [next, ...items.map((it) => ({ ...it, is_active: false }))]);
      setDynamicTips(next.ai_analysis.contextual_recommendations ?? []);
      toast.success(`Regenerated roadmap v${next.version} around remaining gaps`);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setRegenerating(false);
    }
  };

  const handleToggleTopic = async (moduleId: string, topicKey: string, completed: boolean) => {
    if (!active) return;
    setTogglingTopic(topicKey);
    try {
      const res = await updatePlannerTopic(active.id, moduleId, topicKey, {
        completed,
        status: completed ? "completed" : "not_started",
        include_ai_recommendations: includeAi,
      });
      setActive(res.roadmap);
      setList((items) => items.map((it) => (it.id === res.roadmap.id ? res.roadmap : it)));
      setDynamicTips(res.contextual_recommendations);
      setRemainingGaps(res.remaining_gaps);
      if (res.promoted_skills.length > 0) {
        toast.success(`Progress updated! Skill covered: ${res.promoted_skills.join(", ")}`);
      }
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setTogglingTopic(null);
    }
  };

  const handleDelete = async (roadmap: LearningRoadmap) => {
    if (!window.confirm(`Delete "${roadmap.title}"? This cannot be undone.`)) return;
    setDeleting(true);
    try {
      await deleteLearningRoadmap(roadmap.id);
      const remaining = list.filter((it) => it.id !== roadmap.id);
      setList(remaining);
      setActive(remaining[0] ?? null);
      toast.success("Roadmap deleted");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  };

  const generatorCard = (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Sparkles className="h-4 w-4 text-primary" /> Plan your roadmap
        </CardTitle>
        <CardDescription>
          Sized to your weekly hours, duration, priorities, and confirmed skill gaps.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleGenerate} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="roadmap-role">Target role</Label>
            <Input
              id="roadmap-role"
              list="roadmap-role-options"
              placeholder="e.g. Backend Developer"
              value={targetRole}
              onChange={(event) => setTargetRole(event.target.value)}
              required
            />
            <datalist id="roadmap-role-options">
              {roleOptions.map((role) => (
                <option key={role} value={role} />
              ))}
            </datalist>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="roadmap-job">Target job (optional)</Label>
            <Select
              id="roadmap-job"
              value={targetJobId}
              onChange={(event) => setTargetJobId(event.target.value)}
            >
              <option value="">Use role track requirements</option>
              {contextJobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.title} @ {job.company}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="roadmap-skills">Additional skills (optional)</Label>
            <Input
              id="roadmap-skills"
              placeholder="Python, SQL, Git"
              value={skillsInput}
              onChange={(event) => setSkillsInput(event.target.value)}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="roadmap-hours">Hours / week</Label>
              <Input
                id="roadmap-hours"
                type="number"
                min={1}
                max={40}
                value={hours}
                onChange={(event) => setHours(Number(event.target.value))}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="roadmap-weeks">Duration (weeks)</Label>
              <Input
                id="roadmap-weeks"
                type="number"
                min={1}
                max={24}
                value={durationWeeks}
                onChange={(event) => setDurationWeeks(Number(event.target.value))}
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <Label>Career priorities</Label>
            <div className="flex flex-wrap gap-1.5">
              {CAREER_PRIORITIES.map((item) => {
                const selected = priorities.includes(item.id);
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => togglePriority(item.id)}
                    className={cn(
                      "rounded-full border px-2.5 py-1 text-xs transition-colors",
                      selected
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-input text-muted-foreground hover:bg-accent",
                    )}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            <input
              type="checkbox"
              checked={includeAi}
              onChange={(event) => setIncludeAi(event.target.checked)}
              className="rounded border-input"
            />
            Use Groq AI for tailored goals, exercises & next-step tips
          </label>

          {formError && (
            <Alert variant="destructive">
              <AlertTriangle className="h-4 w-4" />
              <AlertDescription>{formError}</AlertDescription>
            </Alert>
          )}

          <Button type="submit" className="w-full" disabled={generating}>
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Generating plan...
              </>
            ) : (
              <>
                <Plus className="h-4 w-4" /> Generate learning roadmap
              </>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );

  if (loading) {
    return (
      <div>
        <PageHeader
          title="Learning Roadmap"
          description="Dynamic weekly timeline powered by verified courses, skill gaps, and progress tracking."
        />
        <PageLoader label="Loading your learning roadmap" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Learning Roadmap"
        description="Dynamic weekly timeline powered by verified courses, skill gaps, and progress tracking."
        action={
          <div className="flex flex-wrap gap-2">
            {active && (
              <Button variant="outline" onClick={() => void handleRegenerate()} disabled={regenerating}>
                {regenerating ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <RefreshCw className="h-4 w-4" />
                )}
                Regenerate roadmap
              </Button>
            )}
            <Button asChild variant="outline">
              <Link to="/app/skill-gap">Review skill gaps</Link>
            </Button>
          </div>
        }
      />

      {loadError && (
        <Alert variant="warning">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Could not load saved roadmaps</AlertTitle>
          <AlertDescription>{loadError}</AlertDescription>
        </Alert>
      )}

      <Tabs defaultValue="timeline" className="space-y-4">
        <TabsList>
          <TabsTrigger value="timeline">Roadmap Timeline</TabsTrigger>
          <TabsTrigger value="courses">Verified Courses ({catalogCourses.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="timeline" className="space-y-4">
          {!active ? (
            <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
              <EmptyState
                icon={Map}
                title="No learning roadmap yet"
                description="Choose your target role, weekly study hours, and duration to generate a personalized roadmap with verified courses, weekly goals, daily tasks, and project milestones."
                className="h-full"
              />
              {generatorCard}
            </div>
          ) : (
            <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
              <div className="space-y-4">
                <Card>
                  <CardHeader className="space-y-4 border-b">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <CardTitle className="text-xl">{active.title}</CardTitle>
                          <Badge variant="outline">v{active.version}</Badge>
                          <Badge variant={active.generation_mode === "ai" ? "success" : "secondary"}>
                            {active.generation_mode === "ai" ? "Groq AI Plan" : "Deterministic Plan"}
                          </Badge>
                        </div>
                        <CardDescription className="max-w-2xl leading-relaxed">
                          {active.summary}
                        </CardDescription>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-8 w-8 text-muted-foreground hover:text-destructive"
                        onClick={() => void handleDelete(active)}
                        disabled={deleting}
                        aria-label="Delete roadmap"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>

                    <div className="grid gap-3 sm:grid-cols-3">
                      <div className="rounded-lg border bg-muted/20 p-3">
                        <p className="text-xs text-muted-foreground">Roadmap progress</p>
                        <p className="text-lg font-bold">{active.progress_pct}%</p>
                        <Progress value={active.progress_pct} className="mt-1.5" />
                      </div>
                      <div className="rounded-lg border bg-muted/20 p-3">
                        <p className="text-xs text-muted-foreground">Readiness score</p>
                        <p className="text-lg font-bold">{active.readiness_score}%</p>
                        <p className="mt-1 text-[11px] text-muted-foreground">Backend calculated</p>
                      </div>
                      <div className="rounded-lg border bg-muted/20 p-3">
                        <p className="text-xs text-muted-foreground">Tasks completed</p>
                        <p className="text-lg font-bold">
                          {active.completed_tasks} / {active.total_tasks}
                        </p>
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          {active.hours_per_week}h/week · {active.duration_weeks} weeks
                        </p>
                      </div>
                    </div>

                    {dynamicTips.length > 0 && (
                      <div className="rounded-lg border border-primary/20 bg-primary/5 p-3">
                        <p className="text-xs font-semibold text-primary">
                          Dynamic next-step guidance
                        </p>
                        <ul className="mt-1.5 space-y-1 text-xs leading-relaxed">
                          {dynamicTips.map((tip) => (
                            <li key={tip}>• {tip}</li>
                          ))}
                        </ul>
                        {remainingGaps.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            <span className="text-[11px] text-muted-foreground">Remaining gaps:</span>
                            {remainingGaps.slice(0, 6).map((gap) => (
                              <Badge key={gap} variant="outline" className="text-[10px]">
                                {gap}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </CardHeader>

                  <CardContent className="pt-6">
                    <ol className="relative space-y-8 border-l border-border pl-6">
                      {active.modules.map((mod) => (
                        <li key={mod.id} className="relative space-y-3">
                          <span
                            className={cn(
                              "absolute -left-[35px] flex h-6 w-6 items-center justify-center rounded-full border-2 border-background text-[10px] font-bold text-primary-foreground",
                              mod.status === "completed" ? "bg-emerald-500" : "bg-primary",
                            )}
                          >
                            {mod.status === "completed" ? (
                              <Check className="h-3.5 w-3.5" />
                            ) : (
                              mod.week_number
                            )}
                          </span>

                          <div className="space-y-1.5">
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-sm font-semibold">{mod.title}</h3>
                              <Badge variant={PRIORITY_BADGE[mod.priority]} className="capitalize">
                                {mod.priority} priority
                              </Badge>
                              <Badge variant="secondary" className="gap-1">
                                <Clock className="h-3 w-3" /> {mod.estimated_hours}h
                              </Badge>
                              <Badge variant="outline" className="capitalize">
                                {mod.status.replace("_", " ")} · {mod.progress_pct}%
                              </Badge>
                            </div>
                            <p className="flex items-start gap-1.5 text-xs leading-relaxed text-muted-foreground">
                              <Target className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                              <span>{mod.weekly_goal}</span>
                            </p>
                            {mod.focus_skills.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {mod.focus_skills.map((skill) => (
                                  <Badge key={skill} variant="outline" className="text-[10px]">
                                    {skill}
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </div>

                          {/* Daily tasks */}
                          <ul className="space-y-2">
                            {mod.daily_tasks.map((task) => (
                              <li key={task.id}>
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleToggleTopic(mod.id, task.id, !task.completed)
                                  }
                                  disabled={togglingTopic === task.id}
                                  className="flex w-full items-start gap-2.5 rounded-lg border bg-background p-3 text-left transition-colors hover:border-primary/30 hover:bg-accent/50 disabled:opacity-60"
                                >
                                  <span
                                    className={cn(
                                      "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border",
                                      task.completed
                                        ? "border-primary bg-primary text-primary-foreground"
                                        : "border-input",
                                    )}
                                  >
                                    {togglingTopic === task.id ? (
                                      <Loader2 className="h-3 w-3 animate-spin" />
                                    ) : (
                                      task.completed && <Check className="h-3 w-3" />
                                    )}
                                  </span>
                                  <div className="min-w-0 flex-1 space-y-0.5">
                                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                                      <span className="font-semibold text-foreground">
                                        {task.day}
                                      </span>
                                      <span>{task.duration_minutes} min</span>
                                      {task.skill && (
                                        <Badge variant="secondary" className="text-[10px]">
                                          {task.skill}
                                        </Badge>
                                      )}
                                      <span className="capitalize">{task.kind}</span>
                                    </div>
                                    <p
                                      className={cn(
                                        "text-sm leading-snug",
                                        task.completed && "text-muted-foreground line-through",
                                      )}
                                    >
                                      {task.title}
                                    </p>
                                  </div>
                                </button>
                              </li>
                            ))}
                          </ul>

                          {/* Practical exercises & project milestone */}
                          {(mod.practical_exercises.length > 0 || mod.project_milestone) && (
                            <div className="grid gap-2 sm:grid-cols-2">
                              {mod.practical_exercises.length > 0 && (
                                <div className="rounded-lg border bg-muted/20 p-3">
                                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                                    Practical exercises
                                  </p>
                                  <ul className="mt-1.5 space-y-1 text-xs leading-relaxed">
                                    {mod.practical_exercises.map((ex) => (
                                      <li key={ex}>• {ex}</li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              {mod.project_milestone && (
                                <div className="rounded-lg border bg-emerald-500/5 p-3">
                                  <p className="text-[11px] font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                                    Project milestone
                                  </p>
                                  <p className="mt-1.5 text-xs leading-relaxed">
                                    {mod.project_milestone}
                                  </p>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Verified course cards */}
                          {mod.courses.length > 0 && (
                            <div className="grid gap-2 sm:grid-cols-2">
                              {mod.courses.map((course) => (
                                <CourseCard key={course.id} course={course} />
                              ))}
                            </div>
                          )}
                        </li>
                      ))}
                    </ol>
                  </CardContent>
                </Card>

                {list.length > 1 && (
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Roadmap versions</CardTitle>
                      <CardDescription>Switch between active and archived plans.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-2">
                      {list.map((roadmap) => (
                        <button
                          key={roadmap.id}
                          type="button"
                          onClick={() => {
                            setActive(roadmap);
                            setDynamicTips(roadmap.ai_analysis.contextual_recommendations ?? []);
                          }}
                          className={cn(
                            "flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-accent",
                            active.id === roadmap.id && "border-primary/40 bg-primary/5",
                          )}
                        >
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-medium">
                              {roadmap.title} (v{roadmap.version})
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {roadmap.progress_pct}% · {roadmap.status} · Updated{" "}
                              {formatDate(roadmap.updated_at)}
                            </p>
                          </div>
                          <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                        </button>
                      ))}
                    </CardContent>
                  </Card>
                )}
              </div>

              <div className="space-y-4">{generatorCard}</div>
            </div>
          )}
        </TabsContent>

        <TabsContent value="courses" className="space-y-4">
          <Card>
            <CardContent className="flex flex-wrap items-end gap-3 p-4">
              <div className="min-w-[220px] flex-1 space-y-1.5">
                <Label htmlFor="course-search">Search verified resources</Label>
                <Input
                  id="course-search"
                  placeholder="Python, SQL, Docker, React..."
                  value={courseQuery}
                  onChange={(event) => setCourseQuery(event.target.value)}
                />
              </div>
              <div className="w-48 space-y-1.5">
                <Label htmlFor="course-type">Resource type</Label>
                <Select
                  id="course-type"
                  value={courseTypeFilter}
                  onChange={(event) => setCourseTypeFilter(event.target.value)}
                >
                  <option value="">All types</option>
                  <option value="docs">Official Docs</option>
                  <option value="course">Free Courses</option>
                  <option value="youtube">YouTube</option>
                  <option value="tutorial">Tutorials</option>
                  <option value="project">Projects</option>
                </Select>
              </div>
              <Button onClick={() => void loadCourses(courseQuery, courseTypeFilter)}>
                <Search className="h-4 w-4" /> Filter
              </Button>
            </CardContent>
          </Card>

          {coursesLoading ? (
            <PageLoader label="Loading verified learning resources" />
          ) : catalogCourses.length === 0 ? (
            <EmptyState
              icon={BookOpen}
              title="No matching courses found"
              description="Try clearing your search or choosing a different resource type."
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {catalogCourses.map((course) => (
                <CourseCard key={course.id} course={course} />
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
