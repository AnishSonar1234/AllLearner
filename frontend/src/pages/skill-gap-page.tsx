import * as React from "react";
import {
  AlertCircle,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Compass,
  Lightbulb,
  Loader2,
  Radar,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";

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
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { fetchRoles, fetchSkillGap } from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type { RoleSummary, SkillGapItem, SkillGapResponse } from "@/types";

const IMPORTANCE_LABEL: Record<string, string> = {
  core: "Core skill",
  advanced: "Advanced",
  tool: "Tool",
};

const PRIORITY_ORDER: Record<string, number> = { high: 0, medium: 1, low: 2 };

const PRIORITY_BADGE: Record<string, "destructive" | "warning" | "secondary"> = {
  high: "destructive",
  medium: "warning",
  low: "secondary",
};

function GapRow({ gap }: { gap: SkillGapItem }) {
  return (
    <div className="rounded-xl border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold">{gap.skill}</span>
          <Badge variant="outline">{IMPORTANCE_LABEL[gap.importance] ?? gap.importance}</Badge>
        </div>
        <Badge variant={PRIORITY_BADGE[gap.priority] ?? "secondary"} className="capitalize">
          {gap.priority} priority
        </Badge>
      </div>
      {gap.resources.length > 0 && (
        <ul className="mt-3 space-y-1.5">
          {gap.resources.map((resource) => (
            <li key={resource.url}>
              <a
                href={resource.url}
                target="_blank"
                rel="noreferrer noopener"
                className="group inline-flex items-start gap-1.5 text-sm text-muted-foreground transition-colors hover:text-primary"
              >
                <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span className="underline-offset-4 group-hover:underline">{resource.title}</span>
                <ArrowUpRight className="mt-0.5 h-3 w-3 shrink-0 opacity-60" />
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function SkillGapPage() {
  useDocumentTitle("Skill Gap Analysis");
  const { profile, loading: profileLoading } = useProfile();

  const [roles, setRoles] = React.useState<RoleSummary[]>([]);
  const [role, setRole] = React.useState("");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [rolesLoading, setRolesLoading] = React.useState(true);
  const [rolesError, setRolesError] = React.useState<string | null>(null);

  const [result, setResult] = React.useState<SkillGapResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const didInit = React.useRef(false);

  const runGap = React.useCallback(async (nextRole: string, skills: string) => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchSkillGap(nextRole, skills);
      setResult(response);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadRoles = React.useCallback(async () => {
    setRolesLoading(true);
    setRolesError(null);
    didInit.current = false;
    try {
      const response = await fetchRoles();
      setRoles(response.roles);
    } catch (err) {
      setRolesError(getApiErrorMessage(err));
    } finally {
      setRolesLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadRoles();
  }, [loadRoles]);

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
    void runGap(matched.name, skills);
  }, [roles, profileLoading, profile, runGap]);

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!role) {
      setError("Choose a target role first.");
      return;
    }
    void runGap(role, skillsInput);
  };

  const selectedRole = roles.find((item) => item.name === role);
  const sortedGaps = React.useMemo(
    () =>
      result
        ? [...result.gaps].sort(
            (a, b) =>
              (PRIORITY_ORDER[a.priority] ?? 9) - (PRIORITY_ORDER[b.priority] ?? 9) ||
              a.skill.localeCompare(b.skill),
          )
        : [],
    [result],
  );

  const highPriority = sortedGaps.filter((gap) => gap.priority === "high");
  const remaining = sortedGaps.filter((gap) => gap.priority !== "high");

  return (
    <div className="space-y-6">
      <PageHeader
        title="Skill Gap Analysis"
        description="Choose a target role and see how ready you are, which skills you already match, and what to learn next."
        action={
          <Badge variant="secondary" className="h-8 px-3">
            {rolesLoading ? "Loading roles..." : `${roles.length} career tracks`}
          </Badge>
        }
      />

      <Card>
        <CardContent className="p-4 sm:p-5">
          <form onSubmit={handleSubmit} className="grid gap-3 lg:grid-cols-[1.1fr_1.6fr_auto] lg:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="gap-role">Target role</Label>
              <Select
                id="gap-role"
                value={role}
                onChange={(event) => {
                  const next = event.target.value;
                  setRole(next);
                  if (next) void runGap(next, skillsInput);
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
              <Label htmlFor="gap-skills">Your current skills</Label>
              <Input
                id="gap-skills"
                placeholder="React, TypeScript, SQL, communication..."
                value={skillsInput}
                onChange={(event) => setSkillsInput(event.target.value)}
              />
            </div>

            <Button type="submit" disabled={loading || rolesLoading || !role}>
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Analysing...
                </>
              ) : (
                <>
                  <Radar className="h-4 w-4" /> Analyse gap
                </>
              )}
            </Button>
          </form>
          {profile?.skills.length ? (
            <p className="mt-2 text-xs text-muted-foreground">
              Pre-filled from your profile. Edit the list to model a different skill set.
            </p>
          ) : (
            <p className="mt-2 text-xs text-muted-foreground">
              Tip: add your skills in{" "}
              <Link to="/app/settings" className="font-medium text-primary hover:underline">
                Settings
              </Link>{" "}
              to keep this pre-filled.
            </p>
          )}
        </CardContent>
      </Card>

      {rolesError ? (
        <PageError
          title="Could not load career tracks"
          message={rolesError}
          onRetry={() => void loadRoles()}
        />
      ) : loading && !result ? (
        <div className="space-y-4">
          <Skeleton className="h-48 w-full rounded-xl" />
          <Skeleton className="h-64 w-full rounded-xl" />
        </div>
      ) : error ? (
        <PageError
          title="Could not analyse your skills"
          message={error}
          onRetry={() => void runGap(role, skillsInput)}
        />
      ) : !result ? (
        <EmptyState
          icon={Radar}
          title="Pick a role to get started"
          description="Choose a target role above and run the analysis to see your readiness score and priority gaps."
        />
      ) : (
        <>
          <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
            <Card>
              <CardHeader className="border-b">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <CardTitle>{result.role.name}</CardTitle>
                    <CardDescription className="max-w-xl leading-relaxed">
                      {result.role.description}
                    </CardDescription>
                  </div>
                  <Button variant="outline" size="sm" asChild>
                    <Link to="/app/roadmap">Build a roadmap</Link>
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-5 pt-5">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Role requirements
                  </p>
                  <div className="mt-2 space-y-2">
                    {[
                      ["Core", result.role.core_skills],
                      ["Advanced", result.role.advanced_skills],
                      ["Tools", result.role.tools],
                    ].map(([label, list]) => (
                      <div key={String(label)} className="flex flex-wrap items-center gap-1.5">
                        <span className="w-16 shrink-0 text-xs text-muted-foreground">
                          {String(label)}
                        </span>
                        {(list as string[]).map((skill) => {
                          const matched = result.matched_skills.some(
                            (item) => item.toLowerCase() === skill.toLowerCase(),
                          );
                          return (
                            <Badge
                              key={skill}
                              variant={matched ? "success" : "outline"}
                              className={cn(!matched && "border-dashed")}
                            >
                              {matched && <CheckCircle2 className="h-3 w-3" />}
                              {skill}
                            </Badge>
                          );
                        })}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-lg border bg-muted/30 p-3 text-sm">
                  <span className="text-muted-foreground">Matched skills</span>
                  <span className="font-semibold">
                    {result.matched_skills.length} of{" "}
                    {result.role.core_skills.length +
                      result.role.advanced_skills.length +
                      result.role.tools.length}
                  </span>
                </div>

                {result.strengths.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      Your strengths for this role
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {result.strengths.map((skill) => (
                        <Badge key={skill} variant="success">
                          {skill}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="items-center text-center">
                <CardTitle className="text-base">Readiness</CardTitle>
                <CardDescription>How close your current skills are.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col items-center gap-4 pb-6">
                <ScoreRing score={result.readiness_score} size={148} label="Role readiness" />
                <p className="max-w-[15rem] text-center text-sm leading-relaxed text-muted-foreground">
                  {result.readiness_score >= 75
                    ? "Strong alignment. Focus on proof of skill and applications."
                    : result.readiness_score >= 50
                      ? "Solid base. Close the highest-priority gaps next."
                      : "Early stage. Start with the core skills below, one at a time."}
                </p>
              </CardContent>
            </Card>
          </div>

          {result.recommended_focus.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Lightbulb className="h-4 w-4 text-amber-500" /> Recommended focus
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {result.recommended_focus.map((item, index) => (
                    <div
                      key={item}
                      className="flex items-start gap-2.5 rounded-lg border bg-muted/20 p-3 text-sm"
                    >
                      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 text-[10px] font-semibold text-primary">
                        {index + 1}
                      </span>
                      <span>{item}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <AlertCircle className="h-4 w-4 text-rose-500" /> Close these first
                </CardTitle>
                <CardDescription>High-priority gaps that unlock the most roles.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {highPriority.length ? (
                  highPriority.map((gap) => <GapRow key={gap.skill} gap={gap} />)
                ) : (
                  <p className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-4 text-sm text-emerald-700 dark:text-emerald-300">
                    No high-priority gaps — you already cover the core requirements. Focus on
                    depth, projects and applications.
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Compass className="h-4 w-4 text-primary" /> Then build breadth
                </CardTitle>
                <CardDescription>Secondary skills and tools worth adding.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {remaining.length ? (
                  remaining.map((gap) => <GapRow key={gap.skill} gap={gap} />)
                ) : (
                  <p className="rounded-lg border bg-muted/30 p-4 text-sm text-muted-foreground">
                    No secondary gaps recorded. Keep your portfolio current and practise
                    articulating your impact.
                  </p>
                )}
              </CardContent>
            </Card>
          </div>

          {result.next_steps.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Sparkles className="h-4 w-4 text-primary" /> Suggested next steps
                </CardTitle>
                {selectedRole && (
                  <CardDescription>For {selectedRole.name}</CardDescription>
                )}
              </CardHeader>
              <CardContent>
                <ul className="space-y-2.5">
                  {result.next_steps.map((step) => (
                    <li key={step} className="flex items-start gap-2 text-sm leading-relaxed">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                      <span>{step}</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-5 flex flex-wrap gap-2">
                  <Button asChild>
                    <Link to="/app/roadmap">Turn this into a roadmap</Link>
                  </Button>
                  <Button asChild variant="outline">
                    <Link to="/app/jobs">See matching jobs</Link>
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      {!rolesLoading && !rolesError && roles.length === 0 && (
        <Alert variant="warning">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>No career tracks available</AlertTitle>
          <AlertDescription>
            The backend returned an empty role catalogue. Check the API configuration.
          </AlertDescription>
        </Alert>
      )}
    </div>
  );
}
