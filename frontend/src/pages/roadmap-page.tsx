import * as React from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  Clock,
  Loader2,
  Map,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Link } from "react-router-dom";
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
import { useDocumentTitle } from "@/hooks/use-document-title";
import {
  deleteRoadmap,
  fetchLatestRoadmap,
  fetchRoadmaps,
  fetchRoles,
  generateRoadmap,
  updateRoadmapTask,
} from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn, formatDate, splitSkills } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type { Roadmap } from "@/types";

function updateRoadmapInList(list: Roadmap[], next: Roadmap): Roadmap[] {
  return list.map((item) => (item.id === next.id ? next : item));
}

export function RoadmapPage() {
  useDocumentTitle("Learning Roadmap");
  const { profile } = useProfile();

  const [active, setActive] = React.useState<Roadmap | null>(null);
  const [list, setList] = React.useState<Roadmap[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);

  const [targetRole, setTargetRole] = React.useState("");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [hours, setHours] = React.useState(6);
  const [roleOptions, setRoleOptions] = React.useState<string[]>([]);
  const [generating, setGenerating] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const [togglingTask, setTogglingTask] = React.useState<string | null>(null);
  const [deleting, setDeleting] = React.useState(false);
  const initialized = React.useRef(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [latest, listed] = await Promise.all([fetchLatestRoadmap(), fetchRoadmaps()]);
      setActive(latest);
      setList(listed.items);
      if (latest) {
        setTargetRole((current) => current || latest.target_role);
      }
    } catch (err) {
      setLoadError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
    fetchRoles()
      .then((response) => setRoleOptions(response.roles.map((role) => role.name)))
      .catch(() => {
        /* Role suggestions are optional. */
      });
  }, [load]);

  React.useEffect(() => {
    if (initialized.current) return;
    if (!profile) return;
    initialized.current = true;
    setTargetRole((current) => current || profile.target_role);
    setSkillsInput((current) => current || profile.skills.join(", "));
  }, [profile]);

  const handleGenerate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!targetRole.trim()) {
      setFormError("Enter the role you are targeting.");
      return;
    }
    setGenerating(true);
    setFormError(null);
    try {
      const next = await generateRoadmap({
        target_role: targetRole.trim(),
        current_skills: splitSkills(skillsInput),
        hours_per_week: hours,
      });
      setActive(next);
      if (next.persisted) {
        setList((items) => [next, ...items.filter((item) => item.id !== next.id)]);
        toast.success("Roadmap generated and saved");
      } else {
        toast.success("Roadmap generated as a preview");
      }
    } catch (err) {
      setFormError(getApiErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleToggle = async (taskId: string, completed: boolean) => {
    if (!active?.id) {
      toast.info("This is a preview. Save requires a database connection.");
      return;
    }
    setTogglingTask(taskId);
    try {
      const next = await updateRoadmapTask(active.id, taskId, completed);
      setActive(next);
      setList((items) => updateRoadmapInList(items, next));
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setTogglingTask(null);
    }
  };

  const handleDelete = async (roadmap: Roadmap) => {
    if (!roadmap.id) return;
    if (!window.confirm(`Delete the ${roadmap.target_role} roadmap? This cannot be undone.`)) {
      return;
    }
    setDeleting(true);
    try {
      await deleteRoadmap(roadmap.id);
      const remaining = list.filter((item) => item.id !== roadmap.id);
      setList(remaining);
      setActive(remaining[0] ?? null);
      toast.success("Roadmap deleted");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setDeleting(false);
    }
  };

  const generator = (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Sparkles className="h-4 w-4 text-primary" /> Generate a roadmap
        </CardTitle>
        <CardDescription>
          We sequence the highest-value skills into stages that fit your weekly time.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleGenerate} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="roadmap-role">Target role</Label>
            <Input
              id="roadmap-role"
              list="roadmap-role-options"
              placeholder="e.g. Frontend Developer"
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
            <Label htmlFor="roadmap-skills">Current skills</Label>
            <Input
              id="roadmap-skills"
              placeholder="React, HTML/CSS, Git"
              value={skillsInput}
              onChange={(event) => setSkillsInput(event.target.value)}
            />
            <p className="text-xs text-muted-foreground">
              Leave blank to use the skills saved in your profile.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="roadmap-hours">Hours per week</Label>
            <Input
              id="roadmap-hours"
              type="number"
              min={1}
              max={40}
              value={hours}
              onChange={(event) => setHours(Number(event.target.value))}
            />
            <p className="text-xs text-muted-foreground">
              Honest hours beat ambitious ones. Stages are sized around this.
            </p>
          </div>

          {formError && (
            <Alert variant="destructive">
              <AlertTriangle className="h-4 w-4" />
              <AlertDescription>{formError}</AlertDescription>
            </Alert>
          )}

          <Button type="submit" className="w-full" disabled={generating}>
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" /> Building your plan...
              </>
            ) : (
              <>
                <Plus className="h-4 w-4" /> Generate roadmap
              </>
            )}
          </Button>
          <p className="text-xs leading-relaxed text-muted-foreground">
            Generating a new roadmap keeps your previous plans, so you can compare directions.
          </p>
        </form>
      </CardContent>
    </Card>
  );

  if (loading) {
    return (
      <div>
        <PageHeader
          title="Learning Roadmap"
          description="A staged plan built from your target role, current skills and available time."
        />
        <PageLoader label="Loading your roadmap" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Learning Roadmap"
        description="A staged plan built from your target role, current skills and available time."
        action={
          <Button variant="outline" onClick={() => void load()}>
            <RefreshCw className="h-4 w-4" /> Refresh
          </Button>
        }
      />

      {loadError && (
        <Alert variant="warning">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Roadmap history is unavailable</AlertTitle>
          <AlertDescription>
            {loadError} You can still generate a preview below — connect the database to save
            progress.
          </AlertDescription>
        </Alert>
      )}

      {!active ? (
        <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
          <EmptyState
            icon={Map}
            title="No roadmap yet"
            description="Tell us the role you want and how many hours you have each week. We will turn your skill gaps into a sequence of stages and tasks."
            className="h-full"
          />
          {generator}
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
          <div className="space-y-4">
            <Card>
              <CardHeader className="space-y-4 border-b">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <CardTitle className="text-xl">{active.target_role}</CardTitle>
                    <CardDescription className="max-w-xl leading-relaxed">
                      {active.summary}
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {active.persisted ? (
                      <Badge variant="success">Saved</Badge>
                    ) : (
                      <Badge variant="warning">Preview only</Badge>
                    )}
                    {active.id && (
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
                    )}
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">
                      {active.completed_tasks} of {active.total_tasks} tasks complete
                    </span>
                    <span className="font-semibold">{active.progress_pct}%</span>
                  </div>
                  <Progress value={active.progress_pct} />
                  {active.updated_at && (
                    <p className="text-xs text-muted-foreground">
                      Last updated {formatDate(active.updated_at)}
                    </p>
                  )}
                </div>
              </CardHeader>

              <CardContent className="pt-6">
                <ol className="relative space-y-6 border-l border-border pl-6">
                  {active.stages.map((stage, index) => {
                    const stageCompleted = stage.tasks.filter((task) => task.completed).length;
                    return (
                      <li key={stage.id} className="relative">
                        <span className="absolute -left-[35px] flex h-6 w-6 items-center justify-center rounded-full border-2 border-background bg-primary text-[10px] font-semibold text-primary-foreground">
                          {index + 1}
                        </span>
                        <div className="space-y-3">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-sm font-semibold">{stage.title}</h3>
                            <Badge variant="secondary" className="gap-1">
                              <Clock className="h-3 w-3" /> {stage.duration}
                            </Badge>
                            <span className="text-xs text-muted-foreground">
                              {stageCompleted}/{stage.tasks.length} done
                            </span>
                          </div>

                          {stage.focus.length > 0 && (
                            <div className="flex flex-wrap gap-1.5">
                              {stage.focus.map((focus) => (
                                <Badge key={focus} variant="outline">
                                  {focus}
                                </Badge>
                              ))}
                            </div>
                          )}

                          <ul className="space-y-2">
                            {stage.tasks.map((task) => (
                              <li key={task.id}>
                                <button
                                  type="button"
                                  onClick={() => void handleToggle(task.id, !task.completed)}
                                  disabled={togglingTask === task.id}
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
                                    {togglingTask === task.id ? (
                                      <Loader2 className="h-3 w-3 animate-spin" />
                                    ) : (
                                      task.completed && <Check className="h-3 w-3" />
                                    )}
                                  </span>
                                  <span
                                    className={cn(
                                      "text-sm leading-relaxed",
                                      task.completed && "text-muted-foreground line-through",
                                    )}
                                  >
                                    {task.title}
                                  </span>
                                </button>
                              </li>
                            ))}
                          </ul>

                          {stage.resources.length > 0 && (
                            <div className="space-y-1.5">
                              {stage.resources.map((resource) => (
                                <a
                                  key={resource.url}
                                  href={resource.url}
                                  target="_blank"
                                  rel="noreferrer noopener"
                                  className="group flex items-start gap-2 text-xs text-muted-foreground transition-colors hover:text-primary"
                                >
                                  <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                                  <span className="underline-offset-4 group-hover:underline">
                                    {resource.title}
                                  </span>
                                  <ArrowUpRight className="mt-0.5 h-3 w-3 shrink-0 opacity-60" />
                                </a>
                              ))}
                            </div>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </CardContent>
            </Card>

            {list.length > 1 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Previous roadmaps</CardTitle>
                  <CardDescription>Switch between plans you have generated.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2">
                  {list.map((roadmap) => (
                    <button
                      key={roadmap.id}
                      type="button"
                      onClick={() => setActive(roadmap)}
                      className={cn(
                        "flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-accent",
                        active.id === roadmap.id && "border-primary/40 bg-primary/5",
                      )}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{roadmap.target_role}</p>
                        <p className="text-xs text-muted-foreground">
                          {roadmap.progress_pct}% · {roadmap.total_tasks} tasks
                          {roadmap.updated_at ? ` · ${formatDate(roadmap.updated_at)}` : ""}
                        </p>
                      </div>
                      <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                    </button>
                  ))}
                </CardContent>
              </Card>
            )}
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Progress snapshot</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Tasks complete</span>
                  <span className="font-semibold">{active.completed_tasks}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Tasks remaining</span>
                  <span className="font-semibold">
                    {Math.max(0, active.total_tasks - active.completed_tasks)}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-muted-foreground">Stages</span>
                  <span className="font-semibold">{active.stages.length}</span>
                </div>
                {!active.id && (
                  <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs leading-relaxed text-amber-700 dark:text-amber-300">
                    This plan is not saved because the database is not connected. Add{" "}
                    <code className="font-mono">DATABASE_URL</code> on the backend to track
                    progress.
                  </p>
                )}
                <Button asChild variant="outline" size="sm" className="w-full">
                  <Link to="/app/calendar">
                    Schedule learning time
                  </Link>
                </Button>
              </CardContent>
            </Card>
            {generator}
          </div>
        </div>
      )}
    </div>
  );
}
