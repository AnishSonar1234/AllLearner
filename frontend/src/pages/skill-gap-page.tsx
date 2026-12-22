import * as React from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Compass,
  FolderGit2,
  GraduationCap,
  Loader2,
  Radar,
  Save,
  ShieldCheck,
  Sparkles,
  Youtube,
} from "lucide-react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { ScoreRing } from "@/components/score-ring";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import {
  fetchContextJobs,
  fetchRoles,
  fetchSkillAnalysis,
  saveSkillAssessments,
} from "@/lib/career-api";
import { useProfile } from "@/providers/profile-provider";
import type {
  ClassifiedSkillItem,
  ContextJobOption,
  CourseResourceType,
  ProficiencyLevel,
  RoleSummary,
  SkillAnalysisResponse,
} from "@/types";

const PROFICIENCY_META: Record<
  ProficiencyLevel,
  { label: string; badge: "success" | "secondary" | "warning" | "destructive"; value: number }
> = {
  strong: { label: "Strong", badge: "success", value: 100 },
  intermediate: { label: "Intermediate", badge: "secondary", value: 65 },
  beginner: { label: "Beginner", badge: "warning", value: 30 },
  missing: { label: "Missing", badge: "destructive", value: 0 },
};

const RESOURCE_LABEL: Record<CourseResourceType, string> = {
  docs: "Official Docs",
  course: "Free Course",
  youtube: "YouTube",
  tutorial: "Tutorial",
  project: "Project",
};

function ResourceIcon({ type }: { type: CourseResourceType }) {
  if (type === "youtube") return <Youtube className="h-3.5 w-3.5 shrink-0 text-rose-500" />;
  if (type === "course") return <GraduationCap className="h-3.5 w-3.5 shrink-0 text-primary" />;
  if (type === "project") return <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-emerald-500" />;
  return <BookOpen className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />;
}

const SOURCE_LABEL: Record<string, string> = {
  user_confirmed: "Confirmed by you",
  assessment: "Assessed",
  roadmap_completed: "Roadmap progress",
  profile_unverified: "Profile keyword (unverified)",
  resume_unverified: "Resume keyword (unverified)",
  missing: "Not recorded",
};

export function SkillGapPage() {
  useDocumentTitle("Skill Gap Analysis");
  const { profile, loading: profileLoading } = useProfile();

  const [roles, setRoles] = React.useState<RoleSummary[]>([]);
  const [contextJobs, setContextJobs] = React.useState<ContextJobOption[]>([]);
  const [role, setRole] = React.useState("");
  const [selectedJobId, setSelectedJobId] = React.useState("");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [rolesLoading, setRolesLoading] = React.useState(true);
  const [rolesError, setRolesError] = React.useState<string | null>(null);

  const [analysis, setAnalysis] = React.useState<SkillAnalysisResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [aiLoading, setAiLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const [draftProficiency, setDraftProficiency] = React.useState<Record<string, ProficiencyLevel>>({});
  const [savingSkill, setSavingSkill] = React.useState<string | null>(null);
  const [savingAll, setSavingAll] = React.useState(false);
  const didInit = React.useRef(false);

  const runAnalysis = React.useCallback(
    async (nextRole: string, opts?: { jobId?: string; skills?: string; includeAi?: boolean }) => {
      const includeAi = opts?.includeAi ?? false;
      if (includeAi) setAiLoading(true);
      else setLoading(true);
      setError(null);
      try {
        const res = await fetchSkillAnalysis({
          role: nextRole || undefined,
          job_id: opts?.jobId || undefined,
          skills: opts?.skills || undefined,
          include_ai: includeAi,
        });
        setAnalysis(res);
        const nextDraft: Record<string, ProficiencyLevel> = {};
        for (const item of res.skills) {
          nextDraft[item.skill] = item.current_proficiency;
        }
        setDraftProficiency(nextDraft);
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
        setAiLoading(false);
      }
    },
    [],
  );

  const loadBootstrap = React.useCallback(async () => {
    setRolesLoading(true);
    setRolesError(null);
    didInit.current = false;
    try {
      const [rolesRes, jobsRes] = await Promise.all([
        fetchRoles(),
        fetchContextJobs().catch(() => ({ items: [] })),
      ]);
      setRoles(rolesRes.roles);
      setContextJobs(jobsRes.items);
    } catch (err) {
      setRolesError(getApiErrorMessage(err));
    } finally {
      setRolesLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  React.useEffect(() => {
    if (!roles.length || profileLoading || didInit.current) return;
    didInit.current = true;
    const target = profile?.target_role?.trim().toLowerCase();
    const matched =
      roles.find((item) => item.name.toLowerCase() === target) ??
      roles.find((item) => item.name.toLowerCase().includes(target ?? "___")) ??
      roles[0];
    const skills = profile?.skills.join(", ") ?? "";
    setRole(matched.name);
    setSkillsInput(skills);
    void runAnalysis(matched.name, { skills, includeAi: false });
  }, [roles, profileLoading, profile, runAnalysis]);

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!role && !selectedJobId) {
      setError("Choose a target role or tracked job first.");
      return;
    }
    void runAnalysis(role, { jobId: selectedJobId || undefined, skills: skillsInput, includeAi: false });
  };

  const handleConfirmSkill = async (item: ClassifiedSkillItem) => {
    const level = draftProficiency[item.skill] ?? item.current_proficiency;
    setSavingSkill(item.skill);
    try {
      await saveSkillAssessments([{ skill: item.skill, proficiency: level }]);
      toast.success(`Confirmed ${item.skill} as ${PROFICIENCY_META[level].label}`);
      await runAnalysis(role, { jobId: selectedJobId || undefined, skills: skillsInput, includeAi: false });
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setSavingSkill(null);
    }
  };

  const handleSaveAllConfirmations = async () => {
    if (!analysis) return;
    const items = analysis.skills.map((skill) => ({
      skill: skill.skill,
      proficiency: draftProficiency[skill.skill] ?? skill.current_proficiency,
    }));
    setSavingAll(true);
    try {
      await saveSkillAssessments(items);
      toast.success(`Saved ${items.length} confirmed skill assessments`);
      await runAnalysis(role, { jobId: selectedJobId || undefined, skills: skillsInput, includeAi: false });
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setSavingAll(false);
    }
  };

  const roadmapHref = React.useMemo(() => {
    const params = new URLSearchParams();
    if (analysis?.target_role || role) params.set("role", analysis?.target_role || role);
    if (selectedJobId) params.set("jobId", selectedJobId);
    const qs = params.toString();
    return qs ? `/app/roadmap?${qs}` : "/app/roadmap";
  }, [analysis?.target_role, role, selectedJobId]);

  const unconfirmedCount = analysis?.counts.unconfirmed ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Skill Gap Analysis"
        description="Compare your confirmed skills, resume signals, and target job requirements. Never guess proficiency from keywords alone."
        action={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              onClick={() =>
                void runAnalysis(role, {
                  jobId: selectedJobId || undefined,
                  skills: skillsInput,
                  includeAi: true,
                })
              }
              disabled={aiLoading || loading || (!role && !selectedJobId)}
            >
              {aiLoading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Running AI...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" /> Run Groq AI analysis
                </>
              )}
            </Button>
            <Button asChild>
              <Link to={roadmapHref}>Build learning roadmap</Link>
            </Button>
          </div>
        }
      />

      <Card>
        <CardContent className="p-4 sm:p-5">
          <form
            onSubmit={handleSubmit}
            className="grid gap-3 lg:grid-cols-[1fr_1fr_1.3fr_auto] lg:items-end"
          >
            <div className="space-y-1.5">
              <Label htmlFor="gap-role">Target role</Label>
              <Select
                id="gap-role"
                value={role}
                onChange={(event) => {
                  const next = event.target.value;
                  setRole(next);
                  setSelectedJobId("");
                  if (next) void runAnalysis(next, { skills: skillsInput, includeAi: false });
                }}
                disabled={rolesLoading || roles.length === 0}
              >
                {roles.length === 0 && <option value="">No roles available</option>}
                {roles.map((item) => (
                  <option key={item.slug} value={item.name}>
                    {item.name}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="gap-job">Target job (optional)</Label>
              <Select
                id="gap-job"
                value={selectedJobId}
                onChange={(event) => {
                  const next = event.target.value;
                  setSelectedJobId(next);
                  void runAnalysis(role, {
                    jobId: next || undefined,
                    skills: skillsInput,
                    includeAi: false,
                  });
                }}
              >
                <option value="">Use role track requirements</option>
                {contextJobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title} @ {job.company} ({job.source_tag})
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="gap-skills">Additional profile skills</Label>
              <Input
                id="gap-skills"
                placeholder="Python, SQL, React..."
                value={skillsInput}
                onChange={(event) => setSkillsInput(event.target.value)}
              />
            </div>

            <Button type="submit" disabled={loading || rolesLoading || (!role && !selectedJobId)}>
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Analysing...
                </>
              ) : (
                <>
                  <Radar className="h-4 w-4" /> Analyse
                </>
              )}
            </Button>
          </form>
        </CardContent>
      </Card>

      {rolesError ? (
        <PageError
          title="Could not load career tracks"
          message={rolesError}
          onRetry={() => void loadBootstrap()}
        />
      ) : loading && !analysis ? (
        <div className="space-y-4">
          <Skeleton className="h-44 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      ) : error ? (
        <PageError
          title="Could not analyse your skills"
          message={error}
          onRetry={() =>
            void runAnalysis(role, {
              jobId: selectedJobId || undefined,
              skills: skillsInput,
              includeAi: false,
            })
          }
        />
      ) : !analysis ? (
        <EmptyState
          icon={Radar}
          title="Pick a role or job to analyse"
          description="Select a target role above to see classified proficiency levels, gaps, and verified learning resources."
        />
      ) : (
        <>
          {unconfirmedCount > 0 && (
            <Alert variant="warning">
              <AlertTriangle className="h-4 w-4" />
              <AlertTitle>{unconfirmedCount} unverified skill signal(s) detected</AlertTitle>
              <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
                <span>{analysis.unverified_notice}</span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => void handleSaveAllConfirmations()}
                  disabled={savingAll}
                >
                  {savingAll ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <ShieldCheck className="h-3.5 w-3.5" />
                  )}
                  Confirm all displayed levels
                </Button>
              </AlertDescription>
            </Alert>
          )}

          {/* Classification Summary Cards + Readiness Ring */}
          <div className="grid gap-4 lg:grid-cols-[1fr_280px]">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {(["strong", "intermediate", "beginner", "missing"] as ProficiencyLevel[]).map(
                (level) => {
                  const meta = PROFICIENCY_META[level];
                  const count = analysis.counts[level];
                  const pct = analysis.counts.total
                    ? Math.round((count / analysis.counts.total) * 100)
                    : 0;
                  return (
                    <Card key={level}>
                      <CardContent className="space-y-2 p-4">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                            {meta.label}
                          </span>
                          <Badge variant={meta.badge}>{pct}%</Badge>
                        </div>
                        <p className="text-2xl font-bold">{count}</p>
                        <Progress value={pct} />
                      </CardContent>
                    </Card>
                  );
                },
              )}

              <Card className="sm:col-span-2 xl:col-span-4">
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle className="flex items-center gap-2 text-base">
                        <Sparkles className="h-4 w-4 text-primary" /> AI Skill Analysis
                      </CardTitle>
                      <CardDescription>
                        {analysis.target_job_title ?? analysis.target_role}
                      </CardDescription>
                    </div>
                    <Badge variant={analysis.ai_analysis.mode === "ai" ? "success" : "secondary"}>
                      {analysis.ai_analysis.mode === "ai"
                        ? `Groq AI${analysis.ai_analysis.model ? ` · ${analysis.ai_analysis.model}` : ""}`
                        : "Deterministic analysis"}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {analysis.ai_analysis.readiness_summary}
                  </p>

                  <div className="grid gap-3 md:grid-cols-2">
                    {analysis.ai_analysis.priority_skills.length > 0 && (
                      <div className="rounded-lg border bg-muted/20 p-3">
                        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Priority skills
                        </p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {analysis.ai_analysis.priority_skills.map((skill) => (
                            <Badge key={skill} variant="destructive">
                              {skill}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}

                    {analysis.ai_analysis.weak_areas.length > 0 && (
                      <div className="rounded-lg border bg-muted/20 p-3">
                        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          Weak areas needing depth
                        </p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {analysis.ai_analysis.weak_areas.map((skill) => (
                            <Badge key={skill} variant="warning">
                              {skill}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {analysis.ai_analysis.recommended_projects.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                        Recommended practice projects
                      </p>
                      <div className="grid gap-2 md:grid-cols-2">
                        {analysis.ai_analysis.recommended_projects.map((proj) => (
                          <div key={proj.title} className="rounded-lg border p-3">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-sm font-semibold">{proj.title}</span>
                              <Badge variant="outline" className="capitalize">
                                {proj.difficulty} · {proj.estimated_hours}h
                              </Badge>
                            </div>
                            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                              {proj.description}
                            </p>
                            {proj.skills_practiced.length > 0 && (
                              <div className="mt-2 flex flex-wrap gap-1">
                                {proj.skills_practiced.map((sk) => (
                                  <Badge key={sk} variant="secondary" className="text-[10px]">
                                    {sk}
                                  </Badge>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {analysis.ai_analysis.contextual_recommendations.length > 0 && (
                    <ul className="space-y-1.5 text-sm">
                      {analysis.ai_analysis.contextual_recommendations.map((tip) => (
                        <li key={tip} className="flex items-start gap-2">
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                          <span>{tip}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader className="items-center text-center">
                <CardTitle className="text-base">Backend Readiness</CardTitle>
                <CardDescription>Deterministically calculated score.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col items-center gap-4 pb-6">
                <ScoreRing score={analysis.readiness_score} size={148} label="Readiness" />
                <p className="text-center text-xs leading-relaxed text-muted-foreground">
                  {analysis.disclaimer}
                </p>
                <Button asChild className="w-full">
                  <Link to={roadmapHref}>Generate learning plan</Link>
                </Button>
                <Button asChild variant="outline" className="w-full">
                  <Link to="/app/jobs">See matching jobs</Link>
                </Button>
              </CardContent>
            </Card>
          </div>

          {/* Interactive Skill Proficiency Matrix */}
          <Card>
            <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 border-b">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Compass className="h-4 w-4 text-primary" /> Skill Proficiency Matrix
                </CardTitle>
                <CardDescription>
                  Confirm or update your true proficiency level. Changes are saved to your Neon profile.
                </CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleSaveAllConfirmations()}
                disabled={savingAll}
              >
                {savingAll ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Save className="h-3.5 w-3.5" />
                )}
                Save all levels
              </Button>
            </CardHeader>
            <CardContent className="space-y-3 pt-5">
              {analysis.skills.map((item) => {
                const draft = draftProficiency[item.skill] ?? item.current_proficiency;
                const currentMeta = PROFICIENCY_META[item.current_proficiency];
                return (
                  <div key={item.skill} className="rounded-xl border p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold">{item.skill}</span>
                          <Badge variant="outline" className="capitalize">
                            {item.importance}
                          </Badge>
                          <Badge variant={currentMeta.badge}>{currentMeta.label}</Badge>
                          {item.needs_confirmation && (
                            <Badge variant="warning" className="gap-1">
                              <AlertCircle className="h-3 w-3" /> Unverified
                            </Badge>
                          )}
                          <Badge
                            variant={
                              item.priority === "high"
                                ? "destructive"
                                : item.priority === "medium"
                                  ? "warning"
                                  : "secondary"
                            }
                            className="capitalize"
                          >
                            {item.priority} priority
                          </Badge>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          Required: <strong className="capitalize">{item.required_proficiency}</strong>{" "}
                          · Source: {SOURCE_LABEL[item.proficiency_source] ?? item.proficiency_source}{" "}
                          · Gap score: {item.gap_score}
                        </p>
                      </div>

                      <div className="flex items-center gap-2">
                        <Select
                          aria-label={`Proficiency for ${item.skill}`}
                          value={draft}
                          onChange={(event) =>
                            setDraftProficiency((prev) => ({
                              ...prev,
                              [item.skill]: event.target.value as ProficiencyLevel,
                            }))
                          }
                          className="h-9 w-36"
                        >
                          <option value="missing">Missing</option>
                          <option value="beginner">Beginner</option>
                          <option value="intermediate">Intermediate</option>
                          <option value="strong">Strong</option>
                        </Select>
                        <Button
                          size="sm"
                          variant={draft !== item.current_proficiency || item.needs_confirmation ? "default" : "outline"}
                          onClick={() => void handleConfirmSkill(item)}
                          disabled={savingSkill === item.skill}
                        >
                          {savingSkill === item.skill ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <CheckCircle2 className="h-3.5 w-3.5" />
                          )}
                          Confirm
                        </Button>
                      </div>
                    </div>

                    {item.courses.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {item.courses.map((course) => (
                          <a
                            key={course.id}
                            href={course.url}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1.5 rounded-lg border bg-muted/20 px-2.5 py-1.5 text-xs transition-colors hover:border-primary/40 hover:text-primary"
                          >
                            <ResourceIcon type={course.resource_type} />
                            <span className="max-w-[220px] truncate font-medium">
                              {course.title}
                            </span>
                            <span className="text-[10px] text-muted-foreground">
                              {RESOURCE_LABEL[course.resource_type]}
                            </span>
                            <ArrowUpRight className="h-3 w-3 opacity-60" />
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
