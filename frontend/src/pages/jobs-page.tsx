import * as React from "react";
import {
  BriefcaseBusiness,
  CheckCircle2,
  Clock,
  ExternalLink,
  MapPin,
  RefreshCw,
  Search,
  Sparkles,
  XCircle,
} from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { PageLoader } from "@/components/page-loader";
import { EmptyState, PageError } from "@/components/state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { fetchJobRecommendations } from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn, splitSkills } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type { JobMatch, JobRecommendationResponse } from "@/types";

const LEVEL_LABELS: Record<string, string> = {
  entry: "Entry level",
  mid: "Mid level",
  senior: "Senior",
};

const LEVEL_BADGE: Record<string, "info" | "success" | "warning"> = {
  entry: "success",
  mid: "info",
  senior: "warning",
};

function matchColor(score: number) {
  if (score >= 75) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 50) return "text-amber-600 dark:text-amber-400";
  return "text-rose-600 dark:text-rose-400";
}

function JobCard({ job }: { job: JobMatch }) {
  const [expanded, setExpanded] = React.useState(false);

  return (
    <Card className="card-hover flex h-full flex-col">
      <CardHeader className="space-y-3 pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <CardTitle className="text-base leading-snug">{job.title}</CardTitle>
            <p className="text-sm font-medium text-muted-foreground">{job.company}</p>
          </div>
          <div className="shrink-0 text-right">
            <p className={cn("text-2xl font-semibold tracking-tight", matchColor(job.match_score))}>
              {job.match_score}%
            </p>
            <p className="text-[10px] uppercase tracking-wide text-muted-foreground">
              {job.match_label}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5" /> {job.location}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" /> {job.posted_days_ago}d ago
          </span>
          <span className="inline-flex items-center gap-1">
            <BriefcaseBusiness className="h-3.5 w-3.5" /> {job.employment_type}
          </span>
        </div>

        <div className="flex flex-wrap gap-1.5">
          <Badge variant={LEVEL_BADGE[job.level] ?? "secondary"}>
            {LEVEL_LABELS[job.level] ?? job.level}
          </Badge>
          {job.remote && <Badge variant="secondary">Remote</Badge>}
          <Badge variant="outline">{job.salary_range}</Badge>
          <Badge variant="outline">{job.category}</Badge>
        </div>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-3 pt-0">
        <Progress value={job.match_score} />

        <p className={cn("text-xs leading-relaxed text-muted-foreground", !expanded && "line-clamp-3")}>
          {job.description}
        </p>

        {job.matched_skills.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              You already have
            </p>
            <div className="flex flex-wrap gap-1">
              {job.matched_skills.slice(0, expanded ? undefined : 5).map((skill) => (
                <Badge key={skill} variant="success" className="gap-1">
                  <CheckCircle2 className="h-3 w-3" /> {skill}
                </Badge>
              ))}
              {!expanded && job.matched_skills.length > 5 && (
                <Badge variant="secondary">+{job.matched_skills.length - 5}</Badge>
              )}
            </div>
          </div>
        )}

        {job.missing_skills.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              To strengthen
            </p>
            <div className="flex flex-wrap gap-1">
              {job.missing_skills.slice(0, expanded ? undefined : 4).map((skill) => (
                <Badge key={skill} variant="outline" className="gap-1 border-dashed">
                  <XCircle className="h-3 w-3 text-muted-foreground" /> {skill}
                </Badge>
              ))}
              {!expanded && job.missing_skills.length > 4 && (
                <Badge variant="secondary">+{job.missing_skills.length - 4}</Badge>
              )}
            </div>
          </div>
        )}

        <div className="mt-auto flex items-center justify-between gap-2">
          <Button
            variant="ghost"
            size="sm"
            className="w-fit px-0 text-xs text-muted-foreground hover:bg-transparent hover:text-primary"
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? "Show less" : "Show details"}
          </Button>
          {job.apply_url && (
            <a
              href={job.apply_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
            >
              View posting <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function JobsPage() {
  useDocumentTitle("Job Matches");
  const { profile } = useProfile();

  const [search, setSearch] = React.useState("");
  const [level, setLevel] = React.useState<"" | "entry" | "mid" | "senior">("");
  const [remote, setRemote] = React.useState(false);
  const [source, setSource] = React.useState<"curated" | "live">("curated");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [skillsTouched, setSkillsTouched] = React.useState(false);

  const [result, setResult] = React.useState<JobRecommendationResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(
    async (overrides?: {
      search?: string;
      level?: "" | "entry" | "mid" | "senior";
      remote?: boolean;
      skills?: string;
      source?: "curated" | "live";
    }) => {
      setLoading(true);
      setError(null);
      try {
        const response = await fetchJobRecommendations({
          search: overrides?.search ?? search,
          level: overrides?.level ?? level,
          remote: overrides?.remote ?? remote,
          skills: overrides?.skills ?? (skillsTouched ? skillsInput : ""),
          source: overrides?.source ?? source,
        });
        setResult(response);
        if (!skillsTouched) {
          setSkillsInput(response.profile_skills.join(", "));
        }
      } catch (err) {
        setError(getApiErrorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [search, level, remote, skillsInput, skillsTouched, source],
  );

  React.useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    setSkillsTouched(true);
    void load({ skills: skillsInput });
  };

  const handleReset = () => {
    setSearch("");
    setLevel("");
    setRemote(false);
    setSource("curated");
    setSkillsTouched(false);
    setSkillsInput(profile?.skills.join(", ") ?? "");
    void load({ search: "", level: "", remote: false, skills: "", source: "curated" });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job Matches"
        description="Roles ranked against your current skills, with matched strengths and honest gaps for each one."
        action={
          <div className="flex items-center gap-2">
            <Select
              aria-label="Job feed source"
              value={source}
              onChange={(event) => {
                const nextSource = event.target.value as "curated" | "live";
                setSource(nextSource);
                void load({ source: nextSource });
              }}
              className="w-44"
            >
              <option value="curated">Curated sample roles</option>
              <option value="live">Live remote feed</option>
            </Select>
            <Button variant="outline" onClick={() => void load()} disabled={loading}>
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} /> Refresh
            </Button>
          </div>
        }
      />

      <Alert>
        <Sparkles className="h-4 w-4 text-primary" />
        <AlertTitle>
          {result?.source === "live" ? "Live remote feed" : "Curated sample catalogue"}
        </AlertTitle>
        <AlertDescription>
          {result?.source === "live"
            ? "Live remote listings fetched from the configured public job feed and ranked against your skills. If the feed is unavailable, curated roles are shown automatically."
            : "These are curated sample roles used to demonstrate skill matching. Switch to Live remote feed above to pull current remote openings."}
        </AlertDescription>
      </Alert>

      <Card>
        <CardContent className="p-4 sm:p-5">
          <form onSubmit={handleSubmit} className="grid gap-3 lg:grid-cols-[1.4fr_auto_auto_1.4fr_auto] lg:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="job-search">Search</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="job-search"
                  placeholder="Role, company or keyword"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  className="pl-9"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="job-level">Level</Label>
              <Select
                id="job-level"
                value={level}
                onChange={(event) => setLevel(event.target.value as typeof level)}
                className="lg:w-36"
              >
                <option value="">Any level</option>
                <option value="entry">Entry</option>
                <option value="mid">Mid</option>
                <option value="senior">Senior</option>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label>Work mode</Label>
              <label className="flex h-10 cursor-pointer items-center gap-2 rounded-lg border bg-background px-3 text-sm">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-input accent-primary"
                  checked={remote}
                  onChange={(event) => setRemote(event.target.checked)}
                />
                Remote only
              </label>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="job-skills">Your skills</Label>
              <Input
                id="job-skills"
                placeholder="React, TypeScript, SQL"
                value={skillsInput}
                onChange={(event) => {
                  setSkillsInput(event.target.value);
                  setSkillsTouched(true);
                }}
              />
            </div>

            <div className="flex gap-2">
              <Button type="submit" disabled={loading}>
                {loading ? "Matching..." : "Apply filters"}
              </Button>
              <Button type="button" variant="ghost" onClick={handleReset} disabled={loading}>
                Reset
              </Button>
            </div>
          </form>
          <p className="mt-2 text-xs text-muted-foreground">
            Leave skills blank to use the skills saved in your profile
            {profile?.skills.length ? ` (${splitSkills(profile.skills.join(",")).length} saved)` : ""}.
          </p>
        </CardContent>
      </Card>

      {loading ? (
        <PageLoader label="Loading job matches" />
      ) : error ? (
        <PageError
          title="Could not load job matches"
          message={error}
          onRetry={() => void load()}
        />
      ) : !result || result.jobs.length === 0 ? (
        <EmptyState
          icon={BriefcaseBusiness}
          title="No roles match those filters"
          description="Try clearing the level or remote filter, or add a few more skills to your profile."
          action={
            <Button variant="outline" onClick={handleReset}>
              Reset filters
            </Button>
          }
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm text-muted-foreground">
              Showing <span className="font-medium text-foreground">{result.total}</span> roles
              {result.profile_skills.length > 0 && (
                <>
                  {" "}matched against{" "}
                  <span className="font-medium text-foreground">
                    {result.profile_skills.length}
                  </span>{" "}
                  skills
                </>
              )}
            </p>
            {result.profile_skills.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {result.profile_skills.slice(0, 8).map((skill) => (
                  <Badge key={skill} variant="secondary">
                    {skill}
                  </Badge>
                ))}
                {result.profile_skills.length > 8 && (
                  <Badge variant="outline">+{result.profile_skills.length - 8}</Badge>
                )}
              </div>
            )}
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {result.jobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>

          <p className="text-xs leading-relaxed text-muted-foreground">{result.disclaimer}</p>
        </>
      )}
    </div>
  );
}
