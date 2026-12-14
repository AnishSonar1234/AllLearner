import * as React from "react";
import {
  Bookmark,
  BookmarkCheck,
  BriefcaseBusiness,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  Filter,
  GraduationCap,
  MapPin,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Trash2,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { PageLoader } from "@/components/page-loader";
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
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import {
  analyzeJobMatch,
  createApplication,
  deleteApplication,
  fetchApplications,
  fetchJobDetail,
  fetchJobRecommendations,
  fetchSavedJobs,
  saveJob,
  syncJobFeeds,
  unsaveJob,
  updateApplication,
} from "@/lib/career-api";
import { cn, formatDate, splitSkills } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type {
  ApplicationItem,
  ApplicationStatus,
  JobMatch,
  JobRecommendationResponse,
  JobSortField,
  JobSortOrder,
  SavedJob,
  WorkMode,
} from "@/types";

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

const WORK_MODE_LABELS: Record<WorkMode, string> = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "On-site",
};

const STATUS_LABELS: Record<ApplicationStatus, string> = {
  saved: "Saved",
  applied: "Applied",
  interviewing: "Interviewing",
  selected: "Selected",
  rejected: "Rejected",
};

const STATUS_VARIANTS: Record<
  ApplicationStatus,
  "secondary" | "info" | "warning" | "success" | "destructive"
> = {
  saved: "secondary",
  applied: "info",
  interviewing: "warning",
  selected: "success",
  rejected: "destructive",
};

function matchColor(score: number) {
  if (score >= 75) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 50) return "text-amber-600 dark:text-amber-400";
  return "text-rose-600 dark:text-rose-400";
}

function workModeLabel(job: JobMatch): string {
  if (job.work_mode && WORK_MODE_LABELS[job.work_mode]) {
    return WORK_MODE_LABELS[job.work_mode];
  }
  return job.remote ? "Remote" : "On-site";
}

interface JobCardProps {
  job: JobMatch;
  busyId: string | null;
  onInspect: (job: JobMatch) => void;
  onToggleSave: (job: JobMatch) => void;
  onQuickApply: (job: JobMatch) => void;
}

function JobCard({
  job,
  busyId,
  onInspect,
  onToggleSave,
  onQuickApply,
}: JobCardProps) {
  const isBusy = busyId === job.id;

  return (
    <Card className="card-hover flex h-full flex-col">
      <CardHeader className="space-y-3 pb-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <CardTitle className="text-base leading-snug">{job.title}</CardTitle>
            <p className="flex items-center gap-1.5 text-sm font-medium text-muted-foreground">
              <Building2 className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{job.company}</span>
            </p>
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
          <Badge variant="secondary">{workModeLabel(job)}</Badge>
          {job.salary_range && job.salary_range !== "Not disclosed" && (
            <Badge variant="outline">{job.salary_range}</Badge>
          )}
          {job.source && <Badge variant="outline">{job.source}</Badge>}
          {job.application_status && (
            <Badge variant={STATUS_VARIANTS[job.application_status]}>
              {STATUS_LABELS[job.application_status]}
            </Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="flex flex-1 flex-col gap-3 pt-0">
        <Progress value={job.match_score} />

        {job.experience_compatibility && (
          <p className="text-[11px] font-medium text-muted-foreground">
            Experience fit:{" "}
            <span className="text-foreground">{job.experience_compatibility}</span>
          </p>
        )}

        <p className="line-clamp-3 text-xs leading-relaxed text-muted-foreground">
          {job.recommendation_explanation || job.description}
        </p>

        {job.matched_skills.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Matching skills
            </p>
            <div className="flex flex-wrap gap-1">
              {job.matched_skills.slice(0, 5).map((skill) => (
                <Badge key={skill} variant="success" className="gap-1">
                  <CheckCircle2 className="h-3 w-3" /> {skill}
                </Badge>
              ))}
              {job.matched_skills.length > 5 && (
                <Badge variant="secondary">+{job.matched_skills.length - 5}</Badge>
              )}
            </div>
          </div>
        )}

        {job.missing_skills.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Missing skills
            </p>
            <div className="flex flex-wrap gap-1">
              {job.missing_skills.slice(0, 4).map((skill) => (
                <Badge key={skill} variant="outline" className="gap-1 border-dashed">
                  <XCircle className="h-3 w-3 text-muted-foreground" /> {skill}
                </Badge>
              ))}
              {job.missing_skills.length > 4 && (
                <Badge variant="secondary">+{job.missing_skills.length - 4}</Badge>
              )}
            </div>
          </div>
        )}

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t pt-3">
          <div className="flex items-center gap-1.5">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => onInspect(job)}
            >
              Details &amp; AI Match
            </Button>
            <Button
              type="button"
              variant={job.is_saved ? "secondary" : "ghost"}
              size="sm"
              disabled={isBusy}
              onClick={() => onToggleSave(job)}
              aria-label={job.is_saved ? `Unsave ${job.title}` : `Save ${job.title}`}
            >
              {job.is_saved ? (
                <BookmarkCheck className="h-4 w-4 text-primary" />
              ) : (
                <Bookmark className="h-4 w-4" />
              )}
            </Button>
          </div>

          <div className="flex items-center gap-2">
            {!job.application_status && (
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={isBusy}
                onClick={() => onQuickApply(job)}
              >
                <Send className="h-3.5 w-3.5" /> Track applied
              </Button>
            )}
            {job.apply_url && (
              <a
                href={job.apply_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
              >
                Apply <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function JobsPage() {
  useDocumentTitle("Job Matches");
  const { profile } = useProfile();

  const [activeTab, setActiveTab] = React.useState<"discover" | "saved" | "applications">(
    "discover",
  );

  // Filters & sorting
  const [search, setSearch] = React.useState("");
  const [roleFilter, setRoleFilter] = React.useState("");
  const [companyFilter, setCompanyFilter] = React.useState("");
  const [locationFilter, setLocationFilter] = React.useState("");
  const [workMode, setWorkMode] = React.useState<"" | WorkMode>("");
  const [level, setLevel] = React.useState<"" | "entry" | "mid" | "senior">("");
  const [skillFilter, setSkillFilter] = React.useState("");
  const [skillsInput, setSkillsInput] = React.useState("");
  const [skillsTouched, setSkillsTouched] = React.useState(false);
  const [source, setSource] = React.useState<string>("curated");
  const [sortBy, setSortBy] = React.useState<JobSortField>("match");
  const [sortOrder, setSortOrder] = React.useState<JobSortOrder>("desc");
  const [page, setPage] = React.useState(1);

  const [result, setResult] = React.useState<JobRecommendationResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [syncing, setSyncing] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  // Saved & Application Tracker states
  const [savedJobs, setSavedJobs] = React.useState<SavedJob[]>([]);
  const [applications, setApplications] = React.useState<ApplicationItem[]>([]);
  const [appSummary, setAppSummary] = React.useState<Record<string, number>>({});
  const [appStatusFilter, setAppStatusFilter] = React.useState<"" | ApplicationStatus>("");
  const [noteDrafts, setNoteDrafts] = React.useState<Record<string, string>>({});
  const [busyJobId, setBusyJobId] = React.useState<string | null>(null);
  const [busyAppId, setBusyAppId] = React.useState<string | null>(null);

  // Detail modal state
  const [selectedJob, setSelectedJob] = React.useState<JobMatch | null>(null);
  const [detailLoading, setDetailLoading] = React.useState(false);
  const [aiRunning, setAiRunning] = React.useState(false);
  const [modalStatus, setModalStatus] = React.useState<ApplicationStatus>("applied");
  const [modalNotes, setModalNotes] = React.useState("");

  const loadRecommendations = React.useCallback(
    async (overrides?: {
      search?: string;
      role?: string;
      company?: string;
      location?: string;
      work_mode?: "" | WorkMode;
      level?: "" | "entry" | "mid" | "senior";
      skill_filter?: string;
      skills?: string;
      source?: string;
      sort_by?: JobSortField;
      sort_order?: JobSortOrder;
      page?: number;
    }) => {
      setLoading(true);
      setError(null);
      try {
        const response = await fetchJobRecommendations({
          search: overrides?.search ?? search,
          role: overrides?.role ?? roleFilter,
          company: overrides?.company ?? companyFilter,
          location: overrides?.location ?? locationFilter,
          work_mode: overrides?.work_mode ?? workMode,
          level: overrides?.level ?? level,
          skill_filter: overrides?.skill_filter ?? skillFilter,
          skills: overrides?.skills ?? (skillsTouched ? skillsInput : ""),
          source: overrides?.source ?? source,
          sort_by: overrides?.sort_by ?? sortBy,
          sort_order: overrides?.sort_order ?? sortOrder,
          page: overrides?.page ?? page,
          page_size: 9,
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
    [
      search,
      roleFilter,
      companyFilter,
      locationFilter,
      workMode,
      level,
      skillFilter,
      skillsInput,
      skillsTouched,
      source,
      sortBy,
      sortOrder,
      page,
    ],
  );

  const loadTrackerData = React.useCallback(async () => {
    try {
      const [savedResp, appsResp] = await Promise.all([
        fetchSavedJobs(),
        fetchApplications(appStatusFilter),
      ]);
      setSavedJobs(savedResp.items);
      setApplications(appsResp.items);
      setAppSummary(appsResp.summary);
      const drafts: Record<string, string> = {};
      for (const app of appsResp.items) {
        drafts[app.id] = app.notes ?? "";
      }
      setNoteDrafts(drafts);
    } catch {
      // Non-blocking if initial load fails on unauthenticated/mocked tests
    }
  }, [appStatusFilter]);

  React.useEffect(() => {
    void loadRecommendations();
    void loadTrackerData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmitFilters = (event: React.FormEvent) => {
    event.preventDefault();
    setSkillsTouched(true);
    setPage(1);
    void loadRecommendations({ skills: skillsInput, page: 1 });
  };

  const handleReset = () => {
    setSearch("");
    setRoleFilter("");
    setCompanyFilter("");
    setLocationFilter("");
    setWorkMode("");
    setLevel("");
    setSkillFilter("");
    setSource("curated");
    setSortBy("match");
    setSortOrder("desc");
    setPage(1);
    setSkillsTouched(false);
    setSkillsInput(profile?.skills.join(", ") ?? "");
    void loadRecommendations({
      search: "",
      role: "",
      company: "",
      location: "",
      work_mode: "",
      level: "",
      skill_filter: "",
      skills: "",
      source: "curated",
      sort_by: "match",
      sort_order: "desc",
      page: 1,
    });
  };

  const handleSyncFeeds = async () => {
    setSyncing(true);
    try {
      const syncResult = await syncJobFeeds({ limit_per_provider: 20 });
      toast.success(
        `Synced ${syncResult.total_fetched} jobs (${syncResult.inserted} new, ${syncResult.updated} updated).`,
      );
      setSource("all");
      setPage(1);
      await loadRecommendations({ source: "all", page: 1 });
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setSyncing(false);
    }
  };

  const handleToggleSave = async (job: JobMatch) => {
    setBusyJobId(job.id);
    try {
      if (job.is_saved) {
        await unsaveJob(job.id);
        toast.success("Removed from saved jobs");
      } else {
        await saveJob(job.id);
        toast.success("Job saved to your shortlist");
      }
      await Promise.all([loadRecommendations(), loadTrackerData()]);
      if (selectedJob?.id === job.id) {
        setSelectedJob((prev) => (prev ? { ...prev, is_saved: !prev.is_saved } : null));
      }
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyJobId(null);
    }
  };

  const handleQuickApply = async (job: JobMatch, targetStatus: ApplicationStatus = "applied") => {
    setBusyJobId(job.id);
    try {
      const app = await createApplication({
        job_id: job.id,
        status: targetStatus,
      });
      toast.success(`Marked "${job.title}" as ${STATUS_LABELS[app.status]}`);
      await Promise.all([loadRecommendations(), loadTrackerData()]);
      if (selectedJob?.id === job.id) {
        setSelectedJob((prev) =>
          prev
            ? {
                ...prev,
                application_status: app.status,
                application_id: app.id,
              }
            : null,
        );
      }
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyJobId(null);
    }
  };

  const handleOpenDetail = async (job: JobMatch) => {
    setSelectedJob(job);
    setModalStatus(job.application_status ?? "applied");
    setModalNotes("");
    setDetailLoading(true);
    try {
      const fresh = await fetchJobDetail(job.id, false);
      setSelectedJob(fresh);
      setModalStatus(fresh.application_status ?? "applied");
    } catch {
      // Keep card snapshot if detail endpoint fails
    } finally {
      setDetailLoading(false);
    }
  };

  const handleRunDeepAiAnalysis = async () => {
    if (!selectedJob) return;
    setAiRunning(true);
    try {
      const updated = await analyzeJobMatch(selectedJob.id, true);
      setSelectedJob(updated);
      toast.success(
        updated.ai_enhanced
          ? "Groq AI match analysis generated."
          : "Updated hybrid compatibility breakdown.",
      );
      await loadRecommendations();
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setAiRunning(false);
    }
  };

  const handleSaveModalApplication = async () => {
    if (!selectedJob) return;
    setBusyJobId(selectedJob.id);
    try {
      const savedApp = await createApplication({
        job_id: selectedJob.id,
        status: modalStatus,
        notes: modalNotes,
      });
      setSelectedJob((prev) =>
        prev
          ? {
              ...prev,
              application_status: savedApp.status,
              application_id: savedApp.id,
            }
          : null,
      );
      toast.success(`Application updated (${STATUS_LABELS[savedApp.status]}).`);
      await Promise.all([loadRecommendations(), loadTrackerData()]);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyJobId(null);
    }
  };

  const handleUpdateApplication = async (
    applicationId: string,
    payload: {
      status?: ApplicationStatus;
      notes?: string;
      interview_date?: string | null;
      clear_interview_date?: boolean;
    },
  ) => {
    setBusyAppId(applicationId);
    try {
      await updateApplication(applicationId, payload);
      toast.success("Application updated");
      await Promise.all([loadTrackerData(), loadRecommendations()]);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyAppId(null);
    }
  };

  const handleDeleteApplication = async (applicationId: string) => {
    setBusyAppId(applicationId);
    try {
      await deleteApplication(applicationId);
      toast.success("Application removed");
      await Promise.all([loadTrackerData(), loadRecommendations()]);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setBusyAppId(null);
    }
  };

  const handleStatusFilterChange = async (nextStatus: "" | ApplicationStatus) => {
    setAppStatusFilter(nextStatus);
    try {
      const resp = await fetchApplications(nextStatus);
      setApplications(resp.items);
      setAppSummary(resp.summary);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    }
  };

  const totalApplications = Object.values(appSummary).reduce((acc, val) => acc + val, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job Finder & Tracker"
        description="Search jobs across providers, inspect transparent hybrid AI compatibility scores, and track every application."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Select
              aria-label="Job feed source"
              value={source}
              onChange={(event) => {
                const nextSource = event.target.value;
                setSource(nextSource);
                setPage(1);
                void loadRecommendations({ source: nextSource, page: 1 });
              }}
              className="w-44"
            >
              <option value="curated">Curated sample roles</option>
              <option value="all">All synced sources</option>
              <option value="live">Live remote feed</option>
              <option value="arbeitnow">Arbeitnow feed</option>
            </Select>
            <Button
              type="button"
              variant="outline"
              onClick={() => void handleSyncFeeds()}
              disabled={syncing}
            >
              <RefreshCw className={cn("h-4 w-4", syncing && "animate-spin")} />
              {syncing ? "Syncing..." : "Sync feeds"}
            </Button>
          </div>
        }
      />

      <Tabs
        value={activeTab}
        onValueChange={(val) => setActiveTab(val as typeof activeTab)}
      >
        <TabsList className="grid w-full max-w-md grid-cols-3">
          <TabsTrigger value="discover">Find Jobs</TabsTrigger>
          <TabsTrigger value="saved">
            Saved ({savedJobs.length})
          </TabsTrigger>
          <TabsTrigger value="applications">
            Tracker ({totalApplications})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="discover" className="space-y-5">
          <Alert>
            <Sparkles className="h-4 w-4 text-primary" />
            <AlertTitle>
              Hybrid AI Job Matching ({result?.source ?? source})
            </AlertTitle>
            <AlertDescription>
              Scores combine deterministic skill coverage (55%), resume &amp; responsibility semantic similarity (20%), experience compatibility (15%), and education fit (10%), paired with optional Groq contextual explanations.
            </AlertDescription>
          </Alert>

          <Card>
            <CardContent className="p-4 sm:p-5 sm:pt-5">
              <form onSubmit={handleSubmitFilters} className="space-y-3">
                <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="job-search">Keyword / Description</Label>
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                      <Input
                        id="job-search"
                        placeholder="Search titles, stacks..."
                        value={search}
                        onChange={(event) => setSearch(event.target.value)}
                        className="pl-9"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-role">Role</Label>
                    <Input
                      id="job-role"
                      placeholder="e.g. Backend, Analyst"
                      value={roleFilter}
                      onChange={(event) => setRoleFilter(event.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-company">Company</Label>
                    <Input
                      id="job-company"
                      placeholder="e.g. Northwind, Cobalt"
                      value={companyFilter}
                      onChange={(event) => setCompanyFilter(event.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-location">Location</Label>
                    <Input
                      id="job-location"
                      placeholder="e.g. Berlin, US, Remote"
                      value={locationFilter}
                      onChange={(event) => setLocationFilter(event.target.value)}
                    />
                  </div>
                </div>

                <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-5 lg:items-end">
                  <div className="space-y-1.5">
                    <Label htmlFor="job-work-mode">Work mode</Label>
                    <Select
                      id="job-work-mode"
                      value={workMode}
                      onChange={(event) => setWorkMode(event.target.value as typeof workMode)}
                    >
                      <option value="">All modes</option>
                      <option value="remote">Remote</option>
                      <option value="hybrid">Hybrid</option>
                      <option value="onsite">On-site</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-level">Experience</Label>
                    <Select
                      id="job-level"
                      value={level}
                      onChange={(event) => setLevel(event.target.value as typeof level)}
                    >
                      <option value="">Any level</option>
                      <option value="entry">Entry</option>
                      <option value="mid">Mid</option>
                      <option value="senior">Senior</option>
                    </Select>
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-skill-filter">Required skill filter</Label>
                    <Input
                      id="job-skill-filter"
                      placeholder="e.g. Python, SQL"
                      value={skillFilter}
                      onChange={(event) => setSkillFilter(event.target.value)}
                    />
                  </div>

                  <div className="space-y-1.5">
                    <Label htmlFor="job-skills">Your skills (for score)</Label>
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

                  <div className="space-y-1.5">
                    <Label htmlFor="job-sort">Sort by</Label>
                    <Select
                      id="job-sort"
                      value={`${sortBy}:${sortOrder}`}
                      onChange={(event) => {
                        const [nextSort, nextOrder] = event.target.value.split(":") as [
                          JobSortField,
                          JobSortOrder,
                        ];
                        setSortBy(nextSort);
                        setSortOrder(nextOrder);
                        setPage(1);
                        void loadRecommendations({
                          sort_by: nextSort,
                          sort_order: nextOrder,
                          page: 1,
                        });
                      }}
                    >
                      <option value="match:desc">Best match</option>
                      <option value="recent:desc">Most recent</option>
                      <option value="salary:desc">Highest salary</option>
                      <option value="company:asc">Company (A-Z)</option>
                    </Select>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <p className="text-xs text-muted-foreground">
                    Leave &quot;Your skills&quot; blank to automatically merge your profile and latest parsed resume
                    {profile?.skills.length ? ` (${splitSkills(profile.skills.join(",")).length} saved)` : ""}.
                  </p>
                  <div className="flex gap-2">
                    <Button type="button" variant="ghost" onClick={handleReset} disabled={loading}>
                      Reset
                    </Button>
                    <Button type="submit" disabled={loading}>
                      <Filter className="h-4 w-4" />
                      {loading ? "Matching..." : "Apply filters"}
                    </Button>
                  </div>
                </div>
              </form>
            </CardContent>
          </Card>

          {loading ? (
            <PageLoader label="Scoring job matches" />
          ) : error ? (
            <PageError
              title="Could not load job matches"
              message={error}
              onRetry={() => void loadRecommendations()}
            />
          ) : !result || result.jobs.length === 0 ? (
            <EmptyState
              icon={BriefcaseBusiness}
              title="No roles match those filters"
              description="Try clearing a filter or syncing external job feeds above."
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
                  Showing <span className="font-medium text-foreground">{result.jobs.length}</span> of{" "}
                  <span className="font-medium text-foreground">{result.total}</span> roles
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
                  <JobCard
                    key={job.id}
                    job={job}
                    busyId={busyJobId}
                    onInspect={(item) => void handleOpenDetail(item)}
                    onToggleSave={(item) => void handleToggleSave(item)}
                    onQuickApply={(item) => void handleQuickApply(item, "applied")}
                  />
                ))}
              </div>

              {(result.total_pages ?? 1) > 1 && (
                <div className="flex items-center justify-between border-t pt-4">
                  <p className="text-xs text-muted-foreground">
                    Page {result.page ?? page} of {result.total_pages ?? 1}
                  </p>
                  <div className="flex gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={(result.page ?? page) <= 1 || loading}
                      onClick={() => {
                        const prev = Math.max(1, (result.page ?? page) - 1);
                        setPage(prev);
                        void loadRecommendations({ page: prev });
                      }}
                    >
                      <ChevronLeft className="h-4 w-4" /> Previous
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={(result.page ?? page) >= (result.total_pages ?? 1) || loading}
                      onClick={() => {
                        const next = (result.page ?? page) + 1;
                        setPage(next);
                        void loadRecommendations({ page: next });
                      }}
                    >
                      Next <ChevronRight className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              )}

              <p className="text-xs leading-relaxed text-muted-foreground">{result.disclaimer}</p>
            </>
          )}
        </TabsContent>

        <TabsContent value="saved" className="space-y-4">
          {savedJobs.length === 0 ? (
            <EmptyState
              icon={Bookmark}
              title="No saved jobs yet"
              description="Bookmark roles from Find Jobs to compare matches and apply when ready."
              action={
                <Button variant="outline" onClick={() => setActiveTab("discover")}>
                  Browse jobs
                </Button>
              }
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {savedJobs.map((entry) => (
                <Card key={entry.id}>
                  <CardHeader className="pb-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <CardTitle className="text-base">{entry.job.title}</CardTitle>
                        <CardDescription>
                          {entry.job.company} · {entry.job.location}
                        </CardDescription>
                      </div>
                      <span className={cn("text-xl font-semibold", matchColor(entry.job.match_score))}>
                        {entry.job.match_score}%
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 pt-0">
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="secondary">{workModeLabel(entry.job)}</Badge>
                      <Badge variant="outline">{entry.job.salary_range}</Badge>
                      {entry.job.application_status && (
                        <Badge variant={STATUS_VARIANTS[entry.job.application_status]}>
                          {STATUS_LABELS[entry.job.application_status]}
                        </Badge>
                      )}
                    </div>
                    <p className="line-clamp-2 text-xs text-muted-foreground">
                      {entry.job.recommendation_explanation || entry.job.description}
                    </p>
                    <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-3">
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => void handleOpenDetail(entry.job)}
                        >
                          Details
                        </Button>
                        {!entry.job.application_status && (
                          <Button
                            type="button"
                            size="sm"
                            disabled={busyJobId === entry.job.id}
                            onClick={() => void handleQuickApply(entry.job, "applied")}
                          >
                            Mark applied
                          </Button>
                        )}
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        disabled={busyJobId === entry.job.id}
                        onClick={() => void handleToggleSave(entry.job)}
                      >
                        <Trash2 className="h-4 w-4 text-muted-foreground" /> Remove
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>

        <TabsContent value="applications" className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-5">
            {(["saved", "applied", "interviewing", "selected", "rejected"] as ApplicationStatus[]).map(
              (statusKey) => (
                <Card key={statusKey}>
                  <CardContent className="p-3.5 sm:p-3.5">
                    <p className="text-xs font-medium text-muted-foreground">
                      {STATUS_LABELS[statusKey]}
                    </p>
                    <p className="mt-1 text-2xl font-semibold">{appSummary[statusKey] ?? 0}</p>
                  </CardContent>
                </Card>
              ),
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant={appStatusFilter === "" ? "default" : "outline"}
              onClick={() => void handleStatusFilterChange("")}
            >
              All ({totalApplications})
            </Button>
            {(["saved", "applied", "interviewing", "selected", "rejected"] as ApplicationStatus[]).map(
              (statusKey) => (
                <Button
                  key={statusKey}
                  type="button"
                  size="sm"
                  variant={appStatusFilter === statusKey ? "default" : "outline"}
                  onClick={() => void handleStatusFilterChange(statusKey)}
                >
                  {STATUS_LABELS[statusKey]} ({appSummary[statusKey] ?? 0})
                </Button>
              ),
            )}
          </div>

          {applications.length === 0 ? (
            <EmptyState
              icon={Send}
              title="No tracked applications"
              description="Mark roles as Applied from Find Jobs or Saved Jobs to track interviews, offers, and notes."
              action={
                <Button variant="outline" onClick={() => setActiveTab("discover")}>
                  Explore matches
                </Button>
              }
            />
          ) : (
            <div className="space-y-4">
              {applications.map((app) => {
                const isBusy = busyAppId === app.id;
                const interviewValue = app.interview_date
                  ? app.interview_date.slice(0, 10)
                  : "";
                return (
                  <Card key={app.id}>
                    <CardContent className="space-y-4 p-5 sm:p-5">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-base font-semibold">{app.job.title}</h3>
                            <Badge variant={STATUS_VARIANTS[app.status]}>
                              {STATUS_LABELS[app.status]}
                            </Badge>
                            <Badge variant="outline">{app.job.match_score}% match</Badge>
                          </div>
                          <p className="text-sm text-muted-foreground">
                            {app.job.company} · {app.job.location}
                            {app.applied_at ? ` · Applied ${formatDate(app.applied_at)}` : ""}
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          {app.job.apply_url && (
                            <a
                              href={app.job.apply_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                            >
                              Posting <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => void handleOpenDetail(app.job)}
                          >
                            Job &amp; AI Match
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            disabled={isBusy}
                            onClick={() => void handleDeleteApplication(app.id)}
                            aria-label={`Remove ${app.job.title} application`}
                          >
                            <Trash2 className="h-4 w-4 text-muted-foreground" />
                          </Button>
                        </div>
                      </div>

                      <div className="grid gap-3 md:grid-cols-[200px_200px_1fr]">
                        <div className="space-y-1.5">
                          <Label htmlFor={`status-${app.id}`}>Status</Label>
                          <Select
                            id={`status-${app.id}`}
                            value={app.status}
                            disabled={isBusy}
                            onChange={(event) =>
                              void handleUpdateApplication(app.id, {
                                status: event.target.value as ApplicationStatus,
                              })
                            }
                          >
                            <option value="saved">Saved</option>
                            <option value="applied">Applied</option>
                            <option value="interviewing">Interviewing</option>
                            <option value="selected">Selected</option>
                            <option value="rejected">Rejected</option>
                          </Select>
                        </div>

                        <div className="space-y-1.5">
                          <Label htmlFor={`interview-${app.id}`}>Interview date</Label>
                          <Input
                            id={`interview-${app.id}`}
                            type="date"
                            value={interviewValue}
                            disabled={isBusy}
                            onChange={(event) => {
                              const value = event.target.value;
                              void handleUpdateApplication(app.id, {
                                interview_date: value ? `${value}T10:00:00Z` : null,
                                clear_interview_date: !value,
                              });
                            }}
                          />
                        </div>

                        <div className="space-y-1.5">
                          <Label htmlFor={`notes-${app.id}`}>Personal notes</Label>
                          <div className="flex gap-2">
                            <Textarea
                              id={`notes-${app.id}`}
                              rows={2}
                              className="min-h-[44px]"
                              placeholder="Recruiter contact, interview prep, salary discussion..."
                              value={noteDrafts[app.id] ?? ""}
                              onChange={(event) =>
                                setNoteDrafts((prev) => ({
                                  ...prev,
                                  [app.id]: event.target.value,
                                }))
                              }
                            />
                            <Button
                              type="button"
                              size="sm"
                              variant="secondary"
                              disabled={isBusy}
                              onClick={() =>
                                void handleUpdateApplication(app.id, {
                                  notes: noteDrafts[app.id] ?? "",
                                })
                              }
                            >
                              Save note
                            </Button>
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </TabsContent>
      </Tabs>

      <Dialog open={selectedJob !== null} onOpenChange={(open) => !open && setSelectedJob(null)}>
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          {selectedJob && (
            <>
              <DialogHeader>
                <div className="flex flex-wrap items-start justify-between gap-3 pr-6">
                  <div>
                    <DialogTitle className="text-xl">{selectedJob.title}</DialogTitle>
                    <DialogDescription className="mt-1">
                      {selectedJob.company} · {selectedJob.location} · {workModeLabel(selectedJob)} ·{" "}
                      {selectedJob.employment_type}
                    </DialogDescription>
                  </div>
                  <div className="text-right">
                    <span
                      className={cn(
                        "text-3xl font-bold",
                        matchColor(selectedJob.match_score),
                      )}
                    >
                      {selectedJob.match_score}%
                    </span>
                    <p className="text-xs text-muted-foreground">{selectedJob.match_label}</p>
                  </div>
                </div>
              </DialogHeader>

              <div className="space-y-5">
                <div className="flex flex-wrap gap-2">
                  <Badge variant={LEVEL_BADGE[selectedJob.level] ?? "secondary"}>
                    {LEVEL_LABELS[selectedJob.level] ?? selectedJob.level}
                  </Badge>
                  <Badge variant="outline">{selectedJob.salary_range}</Badge>
                  {selectedJob.source && <Badge variant="secondary">Source: {selectedJob.source}</Badge>}
                  {selectedJob.experience_compatibility && (
                    <Badge variant="info">{selectedJob.experience_compatibility}</Badge>
                  )}
                  {selectedJob.education_compatibility && (
                    <Badge variant="outline" className="gap-1">
                      <GraduationCap className="h-3 w-3" /> {selectedJob.education_compatibility}
                    </Badge>
                  )}
                </div>

                {selectedJob.score_breakdown && (
                  <Card>
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <CardTitle className="text-sm">Hybrid Compatibility Breakdown</CardTitle>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={aiRunning || detailLoading}
                          onClick={() => void handleRunDeepAiAnalysis()}
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                          {aiRunning
                            ? "Analyzing with Groq..."
                            : selectedJob.ai_enhanced
                              ? "Refresh Groq AI Analysis"
                              : "Run Groq AI Analysis"}
                        </Button>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="grid gap-3 sm:grid-cols-2">
                        {[
                          { label: "Skill match (55%)", value: selectedJob.score_breakdown.skill_score },
                          { label: "Semantic fit (20%)", value: selectedJob.score_breakdown.semantic_score },
                          { label: "Experience fit (15%)", value: selectedJob.score_breakdown.experience_score },
                          { label: "Education fit (10%)", value: selectedJob.score_breakdown.education_score },
                        ].map((metric) => (
                          <div key={metric.label} className="space-y-1">
                            <div className="flex justify-between text-xs">
                              <span className="text-muted-foreground">{metric.label}</span>
                              <span className="font-medium">{metric.value}%</span>
                            </div>
                            <Progress value={metric.value} />
                          </div>
                        ))}
                      </div>

                      <div className="rounded-lg bg-muted/50 p-3 text-sm leading-relaxed">
                        <div className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                          <span>Recommendation explanation</span>
                          <Badge variant={selectedJob.ai_enhanced ? "success" : "secondary"}>
                            {selectedJob.ai_enhanced ? "Groq AI" : "Hybrid Engine"}
                          </Badge>
                        </div>
                        <p>{selectedJob.recommendation_explanation}</p>
                      </div>

                      {selectedJob.ai_analysis && (
                        <div className="grid gap-3 text-xs sm:grid-cols-2">
                          {selectedJob.ai_analysis.strengths.length > 0 && (
                            <div className="space-y-1 rounded-lg border p-3">
                              <p className="font-semibold text-emerald-700 dark:text-emerald-400">
                                Strengths
                              </p>
                              <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
                                {selectedJob.ai_analysis.strengths.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {selectedJob.ai_analysis.gaps_to_address.length > 0 && (
                            <div className="space-y-1 rounded-lg border p-3">
                              <p className="font-semibold text-amber-700 dark:text-amber-400">
                                Gaps to address
                              </p>
                              <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
                                {selectedJob.ai_analysis.gaps_to_address.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {selectedJob.ai_analysis.tailoring_tips.length > 0 && (
                            <div className="space-y-1 rounded-lg border p-3 sm:col-span-2">
                              <p className="font-semibold">Resume &amp; application tailoring tips</p>
                              <ul className="list-disc space-y-1 pl-4 text-muted-foreground">
                                {selectedJob.ai_analysis.tailoring_tips.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}
                    </CardContent>
                  </Card>
                )}

                <div className="space-y-2">
                  <h4 className="text-sm font-semibold">About the role &amp; company</h4>
                  {selectedJob.company_details?.summary && (
                    <p className="text-xs text-muted-foreground">
                      <span className="font-medium text-foreground">{selectedJob.company}</span>
                      {selectedJob.company_details.industry
                        ? ` (${selectedJob.company_details.industry}`
                        : ""}
                      {selectedJob.company_details.size
                        ? `, ${selectedJob.company_details.size})`
                        : selectedJob.company_details.industry
                          ? ")"
                          : ""}
                      : {selectedJob.company_details.summary}
                    </p>
                  )}
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    {selectedJob.description}
                  </p>
                </div>

                {selectedJob.responsibilities && selectedJob.responsibilities.length > 0 && (
                  <div className="space-y-1.5">
                    <h4 className="text-sm font-semibold">Key responsibilities</h4>
                    <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                      {selectedJob.responsibilities.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="grid gap-3 text-xs sm:grid-cols-2">
                  <div className="rounded-lg border p-3">
                    <p className="font-semibold">Experience requirements</p>
                    <p className="mt-1 text-muted-foreground">
                      {selectedJob.experience_requirements || `${selectedJob.level} level`}
                    </p>
                  </div>
                  <div className="rounded-lg border p-3">
                    <p className="font-semibold">Education requirement</p>
                    <p className="mt-1 text-muted-foreground">
                      {selectedJob.education_requirement || "Relevant degree or practical portfolio"}
                    </p>
                  </div>
                </div>

                <div className="space-y-3 rounded-xl border bg-muted/30 p-4">
                  <h4 className="text-sm font-semibold">Track this opportunity</h4>
                  <div className="grid gap-3 sm:grid-cols-[180px_1fr]">
                    <div className="space-y-1">
                      <Label htmlFor="modal-app-status">Status</Label>
                      <Select
                        id="modal-app-status"
                        value={modalStatus}
                        onChange={(event) =>
                          setModalStatus(event.target.value as ApplicationStatus)
                        }
                      >
                        <option value="saved">Saved</option>
                        <option value="applied">Applied</option>
                        <option value="interviewing">Interviewing</option>
                        <option value="selected">Selected</option>
                        <option value="rejected">Rejected</option>
                      </Select>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="modal-app-notes">Notes</Label>
                      <Input
                        id="modal-app-notes"
                        placeholder="Add personal notes..."
                        value={modalNotes}
                        onChange={(event) => setModalNotes(event.target.value)}
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        disabled={busyJobId === selectedJob.id}
                        onClick={() => void handleSaveModalApplication()}
                      >
                        Save to Tracker
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={busyJobId === selectedJob.id}
                        onClick={() => void handleToggleSave(selectedJob)}
                      >
                        {selectedJob.is_saved ? "Unsave job" : "Save job"}
                      </Button>
                    </div>
                    {selectedJob.apply_url && (
                      <a
                        href={selectedJob.apply_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
                      >
                        Open official application <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
