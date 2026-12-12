import * as React from "react";
import {
  AlertCircle,
  CheckCircle2,
  Circle,
  Clock,
  Download,
  FileText,
  History,
  Loader2,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { toast } from "sonner";

import { PageHeader } from "@/components/page-header";
import { ScoreRing } from "@/components/score-ring";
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
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useDocumentTitle } from "@/hooks/use-document-title";
import {
  analyzeResume,
  downloadResumeFile,
  fetchResumeHistory,
  removeResume,
} from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn, formatDate, relativeTime } from "@/lib/utils";
import type {
  ResumeAnalysis,
  ResumeAnalyzeResponse,
  ResumeHistoryItem,
} from "@/types";

const ALLOWED_TYPES = [".pdf", ".docx", ".txt", ".md"];
const MAX_SIZE_BYTES = 5 * 1024 * 1024;

interface AnalysisView {
  id: string | null;
  filename: string;
  analyzedAt: string;
  analysis: ResumeAnalysis;
  persisted: boolean;
  hasFile: boolean;
}

function fromAnalyzeResponse(response: ResumeAnalyzeResponse): AnalysisView {
  return {
    id: response.id,
    filename: response.filename,
    analyzedAt: response.analyzed_at,
    analysis: response.analysis,
    persisted: response.persisted,
    hasFile: Boolean(response.has_file),
  };
}

function fromHistoryItem(item: ResumeHistoryItem): AnalysisView {
  return {
    id: item.id,
    filename: item.filename,
    analyzedAt: item.created_at,
    analysis: item.analysis,
    persisted: true,
    hasFile: Boolean(item.has_file),
  };
}

function scoreTone(score: number) {
  if (score >= 75) return "success" as const;
  if (score >= 50) return "warning" as const;
  return "destructive" as const;
}

function validateFile(file: File): string | null {
  const lower = file.name.toLowerCase();
  if (!ALLOWED_TYPES.some((extension) => lower.endsWith(extension))) {
    return "Upload a PDF, DOCX, TXT or Markdown file.";
  }
  if (file.size === 0) {
    return "That file is empty. Choose another resume.";
  }
  if (file.size > MAX_SIZE_BYTES) {
    return "File is too large. The maximum size is 5 MB.";
  }
  return null;
}

function AnalysisCard({ view }: { view: AnalysisView }) {
  const { analysis } = view;
  const presentSections = analysis.sections.filter((section) => section.present).length;
  const [downloading, setDownloading] = React.useState(false);

  const handleDownload = async () => {
    if (!view.id) return;
    setDownloading(true);
    try {
      await downloadResumeFile(view.id, view.filename);
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader className="flex-col gap-4 border-b sm:flex-row sm:items-center sm:justify-between sm:space-y-0">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle className="truncate">{view.filename}</CardTitle>
              <Badge variant={scoreTone(analysis.ats_score)}>{analysis.grade}</Badge>
              {!view.persisted && <Badge variant="secondary">Not saved</Badge>}
            </div>
            <CardDescription>
              Analysed {relativeTime(view.analyzedAt)} · {presentSections}/
              {analysis.sections.length} key sections found
            </CardDescription>
          </div>
          <div className="flex items-center gap-4">
            {view.id && view.hasFile && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleDownload()}
                disabled={downloading}
              >
                {downloading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Download className="h-4 w-4" />
                )}
                Download original
              </Button>
            )}
            <ScoreRing score={analysis.ats_score} size={104} />
          </div>
        </CardHeader>
        <CardContent className="space-y-5 pt-5">
          <p className="text-sm leading-relaxed text-muted-foreground">{analysis.summary}</p>

          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {analysis.sections.map((section) => (
              <div
                key={section.name}
                className={cn(
                  "flex items-center gap-2 rounded-lg border px-3 py-2 text-sm",
                  section.present
                    ? "border-emerald-500/25 bg-emerald-500/5"
                    : "border-amber-500/25 bg-amber-500/5",
                )}
              >
                {section.present ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Circle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                )}
                <span className="truncate">{section.name}</span>
                <span className="ml-auto text-xs text-muted-foreground">
                  {section.present ? "Found" : "Missing"}
                </span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-primary" /> Strengths
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2.5">
              {analysis.strengths.map((strength) => (
                <li key={strength} className="flex items-start gap-2 text-sm leading-relaxed">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  <span>{strength}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <AlertCircle className="h-4 w-4 text-amber-500" /> Prioritised fixes
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="space-y-2.5">
              {analysis.suggestions.map((suggestion, index) => (
                <li key={suggestion} className="flex items-start gap-2 text-sm leading-relaxed">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-amber-500/10 text-[10px] font-semibold text-amber-600 dark:text-amber-400">
                    {index + 1}
                  </span>
                  <span>{suggestion}</span>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Skills detected</CardTitle>
            <CardDescription>
              Matched against your target role&apos;s expected skill set where available.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Detected ({analysis.skills.detected.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {analysis.skills.detected.length ? (
                  analysis.skills.detected.map((skill) => (
                    <Badge key={skill} variant="secondary">
                      {skill}
                    </Badge>
                  ))
                ) : (
                  <p className="text-sm text-muted-foreground">No known skills detected.</p>
                )}
              </div>
            </div>
            {analysis.skills.matched.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Matched your target role
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.skills.matched.map((skill) => (
                    <Badge key={skill} variant="success">
                      {skill}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
            {analysis.skills.missing.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Missing for your target role
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.skills.missing.map((skill) => (
                    <Badge key={skill} variant="outline" className="border-dashed">
                      {skill}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
            {analysis.keywords.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Suggested keywords
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {analysis.keywords.map((keyword) => (
                    <Badge key={keyword} variant="info">
                      {keyword}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Document stats</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {[
              ["Words", analysis.stats.word_count.toLocaleString()],
              ["Characters", analysis.stats.character_count.toLocaleString()],
              ["Estimated pages", analysis.stats.estimated_pages],
              ["Email found", analysis.stats.has_email ? "Yes" : "No"],
              ["Phone found", analysis.stats.has_phone ? "Yes" : "No"],
              ["Links found", analysis.stats.has_links ? "Yes" : "No"],
            ].map(([label, value]) => (
              <div key={String(label)} className="flex items-center justify-between gap-3">
                <span className="text-muted-foreground">{label}</span>
                <span className="font-medium">{String(value)}</span>
              </div>
            ))}
            <div className="space-y-1.5 pt-2">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>ATS score</span>
                <span>{analysis.ats_score}/100</span>
              </div>
              <Progress value={analysis.ats_score} />
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export function ResumePage() {
  useDocumentTitle("Resume Analyzer");
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [file, setFile] = React.useState<File | null>(null);
  const [dragging, setDragging] = React.useState(false);
  const [analyzing, setAnalyzing] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [view, setView] = React.useState<AnalysisView | null>(null);
  const [history, setHistory] = React.useState<ResumeHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = React.useState(true);
  const [historyError, setHistoryError] = React.useState<string | null>(null);
  const resultRef = React.useRef<HTMLDivElement>(null);

  const loadHistory = React.useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const response = await fetchResumeHistory();
      setHistory(response.items);
    } catch (err) {
      setHistoryError(getApiErrorMessage(err));
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const pickFile = (next: File) => {
    const problem = validateFile(next);
    if (problem) {
      setError(problem);
      setFile(null);
      return;
    }
    setError(null);
    setFile(next);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) pickFile(dropped);
  };

  const handleAnalyze = async () => {
    if (!file) {
      setError("Choose a resume file first.");
      return;
    }
    setAnalyzing(true);
    setError(null);
    try {
      const response = await analyzeResume(file);
      const next = fromAnalyzeResponse(response);
      setView(next);
      toast.success(`Resume analysed — ${response.analysis.ats_score}/100`);
      setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      await loadHistory();
      window.setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 50);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("Delete this resume analysis? This cannot be undone.")) return;
    try {
      await removeResume(id);
      setHistory((items) => items.filter((item) => item.id !== id));
      if (view?.id === id) setView(null);
      toast.success("Analysis deleted");
    } catch (err) {
      toast.error(getApiErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resume Analyzer"
        description="Upload your resume for an ATS-style score, section checks, skill detection and specific fixes."
        action={
          <Badge variant="secondary" className="h-8 px-3">
            PDF · DOCX · TXT · MD · max 5 MB
          </Badge>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Upload a resume</CardTitle>
            <CardDescription>
              The file is analysed by this app&apos;s backend — it is not sent to a third party.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div
              role="button"
              tabIndex={0}
              onClick={() => inputRef.current?.click()}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  inputRef.current?.click();
                }
              }}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              className={cn(
                "flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors",
                dragging
                  ? "border-primary bg-primary/5"
                  : "border-border hover:border-primary/50 hover:bg-accent/40",
              )}
            >
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
                <UploadCloud className="h-7 w-7" />
              </div>
              {file ? (
                <div className="space-y-1">
                  <p className="flex items-center justify-center gap-2 text-sm font-medium">
                    <FileText className="h-4 w-4" /> {file.name}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {(file.size / 1024).toFixed(0)} KB · ready to analyse
                  </p>
                </div>
              ) : (
                <div className="space-y-1">
                  <p className="text-sm font-medium">
                    Drop your resume here, or click to browse
                  </p>
                  <p className="text-xs text-muted-foreground">
                    We extract the text and score structure, wording and skills.
                  </p>
                </div>
              )}
              <input
                ref={inputRef}
                type="file"
                accept={ALLOWED_TYPES.join(",")}
                className="sr-only"
                onChange={(event) => {
                  const next = event.target.files?.[0];
                  if (next) pickFile(next);
                }}
              />
            </div>

            {file && (
              <div className="flex items-center gap-2">
                <Button onClick={() => void handleAnalyze()} disabled={analyzing}>
                  {analyzing ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" /> Analysing...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4" /> Analyse resume
                    </>
                  )}
                </Button>
                <Button
                  variant="ghost"
                  onClick={() => {
                    setFile(null);
                    setError(null);
                    if (inputRef.current) inputRef.current.value = "";
                  }}
                  disabled={analyzing}
                >
                  <X className="h-4 w-4" /> Clear
                </Button>
              </div>
            )}

            {error && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" />
                <AlertTitle>Could not analyse that file</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <div className="rounded-lg border bg-muted/30 p-4 text-xs leading-relaxed text-muted-foreground">
              <p className="font-medium text-foreground">Tips for a useful score</p>
              <p className="mt-1">
                Use a single-column layout, standard section headings, and include measurable
                outcomes. Scanned image-only PDFs cannot be read as text.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2">
                <History className="h-4 w-4" /> History
              </CardTitle>
              <CardDescription>Your last 20 analyses.</CardDescription>
            </div>
            <Button size="sm" variant="ghost" onClick={() => void loadHistory()}>
              Refresh
            </Button>
          </CardHeader>
          <CardContent>
            {historyLoading ? (
              <div className="space-y-2">
                {Array.from({ length: 3 }).map((_, index) => (
                  <Skeleton key={index} className="h-16 w-full rounded-lg" />
                ))}
              </div>
            ) : historyError ? (
              <div className="space-y-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                <p>{historyError}</p>
                <Button size="sm" variant="outline" onClick={() => void loadHistory()}>
                  Try again
                </Button>
              </div>
            ) : history.length === 0 ? (
              <div className="flex flex-col items-center gap-2 py-8 text-center">
                <Clock className="h-7 w-7 text-muted-foreground/50" />
                <p className="text-sm font-medium">No analyses yet</p>
                <p className="text-xs text-muted-foreground">
                  Your uploaded resumes will appear here.
                </p>
              </div>
            ) : (
              <ul className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
                {history.map((item) => (
                  <li key={item.id}>
                    <div
                      className={cn(
                        "group flex items-center gap-3 rounded-lg border p-3 transition-colors",
                        view?.id === item.id ? "border-primary/40 bg-primary/5" : "hover:bg-accent",
                      )}
                    >
                      <button
                        type="button"
                        className="min-w-0 flex-1 text-left"
                        onClick={() => {
                          setView(fromHistoryItem(item));
                          setError(null);
                          window.setTimeout(() => {
                            resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                          }, 50);
                        }}
                      >
                        <p className="truncate text-sm font-medium">{item.filename}</p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {formatDate(item.created_at)} · {item.ats_score}/100
                        </p>
                      </button>
                      <Badge variant={scoreTone(item.ats_score)}>{item.ats_score}</Badge>
                      <Button
                        size="icon"
                        variant="ghost"
                        className="h-8 w-8 text-muted-foreground opacity-0 transition-opacity hover:text-destructive group-hover:opacity-100"
                        onClick={() => void handleDelete(item.id)}
                        aria-label={`Delete ${item.filename}`}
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
      </div>

      <div ref={resultRef} className="scroll-mt-20">
        {view ? (
          <AnalysisCard view={view} />
        ) : (
          <EmptyState
            icon={FileText}
            title="No analysis selected"
            description="Upload a resume above, or pick a previous analysis from the history to review its score and suggestions."
          />
        )}
      </div>
    </div>
  );
}
