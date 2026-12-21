import * as React from "react";
import {
  AlertCircle,
  ArrowUp,
  BookOpen,
  Bot,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  Loader2,
  MessageSquarePlus,
  MessageSquareText,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Square,
  Trash2,
  User,
  Wand2,
} from "lucide-react";
import { Link } from "react-router-dom";

import { PageHeader } from "@/components/page-header";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import {
  deleteConversation,
  fetchContextJobs,
  fetchConversationDetail,
  fetchConversations,
  fetchRagStatus,
  fetchResumeHistory,
  improveResumeSection,
  reindexRag,
  streamAssistantChat,
} from "@/lib/career-api";
import { cn, formatDate } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type {
  ChatMessage,
  ContextJobOption,
  ConversationSummary,
  RagStatusResponse,
  ResumeHistoryItem,
  ResumeImproveAction,
  ResumeImproveResponse,
  ResumeSectionType,
  SourceReference,
} from "@/types";

const INITIAL_MESSAGE: ChatMessage = {
  role: "assistant",
  content:
    "Hi! I am your RAG-powered AI Career Compass. Ask me to explain your ATS score, identify missing skills, recommend jobs to apply for, suggest projects, prepare interview questions, explain technical concepts, plan your study schedule, or compare your resume against a specific job.\n\nAll answers are grounded strictly in your profile, resume, roadmap, applications, and retrieved career sources.",
};

const STARTER_PROMPTS = [
  "Why is my ATS score low and how can I improve my resume?",
  "Which skills am I missing for my target role?",
  "Which jobs should I apply for based on my profile?",
  "Suggest portfolio projects for my career",
  "Prepare interview questions for my target role",
  "Help me plan a 4-week study schedule",
  "Compare my resume against a specific job description",
  "Explain RAG architecture for an interview",
];

const DISCLAIMER =
  "Guidance is based strictly on your provided profile, resume, career records, and job context. It does not guarantee ATS score changes, interviews, or hiring outcomes.";

const SECTION_OPTIONS: Array<{ value: ResumeSectionType; label: string }> = [
  { value: "summary", label: "Professional Summary" },
  { value: "experience", label: "Work Experience" },
  { value: "projects", label: "Projects" },
  { value: "skills", label: "Skills" },
  { value: "education", label: "Education" },
  { value: "other", label: "Other Section" },
];

const ACTION_OPTIONS: Array<{ value: ResumeImproveAction; label: string }> = [
  { value: "rewrite", label: "Rewrite for clarity" },
  { value: "grammar", label: "Grammar & spelling correction" },
  { value: "achievement", label: "Achievement improvement" },
  { value: "keywords", label: "Keyword optimization" },
  { value: "project", label: "Project description improvement" },
];

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((token, idx) => {
    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-foreground">
          {token.slice(2, -2)}
        </strong>
      );
    }
    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      return (
        <code key={idx} className="rounded bg-muted px-1 py-0.5 text-xs">
          {token.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{token}</React.Fragment>;
  });
}

function splitTableRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

function isTableSeparatorLine(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.includes("|") || !trimmed.includes("-")) return false;
  const cells = splitTableRow(trimmed);
  return cells.length >= 2 && cells.every((cell) => /^:?-{3,}:?$/.test(cell));
}

function MarkdownContent({ content }: { content: string }) {
  const lines = content.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyPrefix: number) => {
    if (!listItems.length) return;
    blocks.push(
      <ul key={`list-${keyPrefix}`} className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed">
        {listItems.map((item, idx) => (
          <li key={idx}>{renderInlineMarkdown(item)}</li>
        ))}
      </ul>,
    );
    listItems = [];
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (!line) {
      flushList(index);
      continue;
    }

    const nextLine = lines[index + 1]?.trim() ?? "";
    if (line.includes("|") && isTableSeparatorLine(nextLine)) {
      flushList(index);
      const headers = splitTableRow(line);
      const rows: string[][] = [];
      let rowCursor = index + 2;
      while (rowCursor < lines.length) {
        const candidate = lines[rowCursor].trim();
        if (!candidate || !candidate.includes("|") || isTableSeparatorLine(candidate)) {
          break;
        }
        rows.push(splitTableRow(candidate));
        rowCursor += 1;
      }

      blocks.push(
        <div key={`table-${index}`} className="my-2 overflow-x-auto rounded-lg border">
          <table className="w-full border-collapse text-left text-xs sm:text-sm">
            <thead className="bg-muted/60">
              <tr>
                {headers.map((header, cellIdx) => (
                  <th
                    key={cellIdx}
                    className="border-b px-3 py-2 font-semibold text-foreground"
                  >
                    {renderInlineMarkdown(header)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIdx) => (
                <tr key={rowIdx} className="border-b last:border-b-0">
                  {headers.map((_, cellIdx) => (
                    <td key={cellIdx} className="px-3 py-2 align-top text-muted-foreground">
                      {renderInlineMarkdown(row[cellIdx] ?? "")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );

      index = rowCursor - 1;
      continue;
    }

    if (line.startsWith("### ")) {
      flushList(index);
      blocks.push(
        <h4 key={`h4-${index}`} className="pt-1 text-sm font-semibold text-foreground">
          {renderInlineMarkdown(line.slice(4))}
        </h4>,
      );
      continue;
    }

    if (line.startsWith("## ") || line.startsWith("# ")) {
      flushList(index);
      const heading = line.replace(/^#{1,3}\s+/, "");
      blocks.push(
        <h3 key={`h3-${index}`} className="pt-1.5 text-sm font-semibold text-foreground">
          {renderInlineMarkdown(heading)}
        </h3>,
      );
      continue;
    }

    if (/^[-*•]\s+/.test(line)) {
      listItems.push(line.replace(/^[-*•]\s+/, ""));
      continue;
    }

    flushList(index);
    blocks.push(
      <p key={`p-${index}`} className="text-sm leading-relaxed">
        {renderInlineMarkdown(line)}
      </p>,
    );
  }

  flushList(lines.length);

  return <div className="space-y-2">{blocks}</div>;
}

function SourcesPanel({ sources }: { sources: SourceReference[] }) {
  const [open, setOpen] = React.useState(false);
  if (!sources.length) return null;

  return (
    <div className="mt-3 border-t pt-2.5">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
      >
        <BookOpen className="h-3.5 w-3.5" />
        <span>Retrieved sources ({sources.length})</span>
        {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((src) => (
            <div
              key={`${src.ref}-${src.source_id || src.source_label}`}
              className="rounded-lg border bg-muted/40 p-2.5 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-foreground">
                  [{src.ref}] {src.source_label}
                </span>
                <div className="flex items-center gap-1.5">
                  <Badge variant="outline" className="text-[10px]">
                    {src.source_type.replace("_", " ")}
                  </Badge>
                  <span className="text-[10px] text-muted-foreground">
                    {Math.round(src.score * 100)}% match
                  </span>
                </div>
              </div>
              <p className="mt-1 line-clamp-2 text-muted-foreground">{src.snippet}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser && "flex-row-reverse")}>
      <div
        className={cn(
          "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
          isUser
            ? "bg-secondary text-secondary-foreground"
            : "bg-gradient-to-br from-indigo-600 to-violet-600 text-white",
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
          isUser
            ? "whitespace-pre-wrap rounded-tr-sm bg-primary text-primary-foreground"
            : "rounded-tl-sm border bg-card",
        )}
      >
        {isUser ? (
          message.content
        ) : (
          <>
            <MarkdownContent content={message.content} />
            {message.sources && message.sources.length > 0 && (
              <SourcesPanel sources={message.sources} />
            )}
            {message.usage && message.usage.total_tokens > 0 && (
              <p className="mt-2 text-[10px] text-muted-foreground">
                {message.model ? `${message.model} · ` : ""}
                {message.usage.total_tokens} tokens ({message.usage.prompt_tokens} in /{" "}
                {message.usage.completion_tokens} out)
              </p>
            )}
          </>
        )}
      </div>
    </div>
  );
}

function ResumeImproverTab({
  targetRole,
  contextJobs,
}: {
  targetRole: string;
  contextJobs: ContextJobOption[];
}) {
  const [sectionType, setSectionType] = React.useState<ResumeSectionType>("experience");
  const [action, setAction] = React.useState<ResumeImproveAction>("achievement");
  const [content, setContent] = React.useState("");
  const [selectedJobId, setSelectedJobId] = React.useState("");
  const [jobDescription, setJobDescription] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [result, setResult] = React.useState<ResumeImproveResponse | null>(null);
  const [copied, setCopied] = React.useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = content.trim();
    if (trimmed.length < 10) {
      setError("Paste at least 10 characters of your resume section to improve.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await improveResumeSection({
        section_type: sectionType,
        action,
        content: trimmed,
        target_role: targetRole || null,
        job_id: selectedJobId || null,
        job_description: jobDescription.trim() || null,
      });
      setResult(response);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const copyImproved = async () => {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.improved_text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      /* Clipboard optional in non-HTTPS test environments. */
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Wand2 className="h-4 w-4 text-primary" />
            Resume Section Editor
          </CardTitle>
          <CardDescription>
            Paste any resume section to refine phrasing, fix grammar, or optimize keywords without
            fabricating facts or metrics.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="improver-section">Resume section</Label>
                <Select
                  id="improver-section"
                  value={sectionType}
                  onChange={(e) => setSectionType(e.target.value as ResumeSectionType)}
                >
                  {SECTION_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="improver-action">Improvement action</Label>
                <Select
                  id="improver-action"
                  value={action}
                  onChange={(e) => setAction(e.target.value as ResumeImproveAction)}
                >
                  {ACTION_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            {contextJobs.length > 0 && (
              <div className="space-y-1.5">
                <Label htmlFor="improver-job">Target saved/matched job (optional)</Label>
                <Select
                  id="improver-job"
                  value={selectedJobId}
                  onChange={(e) => setSelectedJobId(e.target.value)}
                >
                  <option value="">None (use target role)</option>
                  {contextJobs.map((job) => (
                    <option key={job.id} value={job.id}>
                      {job.title} @ {job.company} ({job.source_tag})
                    </option>
                  ))}
                </Select>
              </div>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="improver-content">Original section text</Label>
              <Textarea
                id="improver-content"
                rows={7}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="e.g. Responsible for building backend APIs with Python and FastAPI. Helped with database queries and teh deployment process."
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="improver-jd">Job description for keyword alignment (optional)</Label>
              <Textarea
                id="improver-jd"
                rows={3}
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste job requirements to highlight truthful keyword matches..."
              />
            </div>

            {error && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" />
                <AlertTitle>Could not improve section</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            <Button type="submit" disabled={loading || content.trim().length < 10} className="w-full">
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Improving section...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" /> Improve Section
                </>
              )}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-2">
            <div>
              <CardTitle className="text-base">Improved Output</CardTitle>
              <CardDescription>
                Grounded edits preserving your real qualifications and facts.
              </CardDescription>
            </div>
            {result && (
              <div className="flex items-center gap-2">
                <Badge variant={result.mode === "ai" ? "success" : "secondary"}>
                  {result.mode === "ai" ? "AI model" : "Guided mode"}
                </Badge>
                <Button variant="outline" size="sm" onClick={() => void copyImproved()}>
                  {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied" : "Copy"}
                </Button>
              </div>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {!result && !loading && (
            <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
              Select a resume section and action on the left to generate a truthful, ATS-friendly
              improvement.
            </div>
          )}

          {loading && (
            <div className="flex items-center justify-center gap-2 rounded-lg border p-10 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Refining your section...
            </div>
          )}

          {result && !loading && (
            <>
              <div className="rounded-lg border bg-muted/30 p-3.5">
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Revised text
                </p>
                <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-foreground">
                  {result.improved_text}
                </pre>
              </div>

              {result.changes_made.length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Changes made
                  </p>
                  <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                    {result.changes_made.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.added_keywords.length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Verified keywords supported by your profile
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.added_keywords.map((kw) => (
                      <Badge key={kw} variant="success">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {result.suggested_keywords.length > 0 && (
                <div>
                  <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                    Missing target keywords (add only if you have real experience)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {result.suggested_keywords.map((kw) => (
                      <Badge key={kw} variant="outline">
                        {kw}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {result.warnings.length > 0 && (
                <Alert>
                  <AlertCircle className="h-4 w-4" />
                  <AlertTitle>Anti-fabrication notes</AlertTitle>
                  <AlertDescription>
                    <ul className="list-disc space-y-1 pl-4 text-xs">
                      {result.warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  </AlertDescription>
                </Alert>
              )}

              <p className="text-[11px] text-muted-foreground">
                {result.disclaimer}
                {result.usage && result.usage.total_tokens > 0
                  ? ` · ${result.usage.total_tokens} tokens`
                  : ""}
              </p>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function AssistantPage() {
  useDocumentTitle("Career Assistant");
  const { profile } = useProfile();

  const [messages, setMessages] = React.useState<ChatMessage[]>([INITIAL_MESSAGE]);
  const [input, setInput] = React.useState("");
  const [sending, setSending] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [mode, setMode] = React.useState<"ai" | "guided" | null>(null);
  const [ragBackend, setRagBackend] = React.useState<string | null>(null);
  const [suggested, setSuggested] = React.useState<string[]>(STARTER_PROMPTS);

  // Persistent conversation state
  const [conversations, setConversations] = React.useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = React.useState<string | null>(null);
  const [loadingConversations, setLoadingConversations] = React.useState(false);
  const [loadingThread, setLoadingThread] = React.useState(false);

  // Career & RAG context
  const [resumes, setResumes] = React.useState<ResumeHistoryItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = React.useState<string>("");
  const [contextJobs, setContextJobs] = React.useState<ContextJobOption[]>([]);
  const [selectedJobId, setSelectedJobId] = React.useState<string>("");
  const [jobTitle, setJobTitle] = React.useState("");
  const [jobDescription, setJobDescription] = React.useState("");
  const [ragStatus, setRagStatus] = React.useState<RagStatusResponse | null>(null);
  const [reindexing, setReindexing] = React.useState(false);

  const scrollRef = React.useRef<HTMLDivElement>(null);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => () => abortRef.current?.abort(), []);

  const refreshConversations = React.useCallback(async () => {
    setLoadingConversations(true);
    try {
      const response = await fetchConversations();
      setConversations(response.items);
    } catch {
      /* Conversations may be unavailable in mock/offline environments. */
    } finally {
      setLoadingConversations(false);
    }
  }, []);

  React.useEffect(() => {
    let active = true;
    fetchResumeHistory()
      .then((response) => {
        if (!active) return;
        setResumes(response.items);
        if (response.items[0]) {
          setSelectedResumeId(response.items[0].id);
        }
      })
      .catch(() => {});

    fetchContextJobs()
      .then((response) => {
        if (!active) return;
        setContextJobs(response.items);
      })
      .catch(() => {});

    fetchRagStatus()
      .then((status) => {
        if (!active) return;
        setRagStatus(status);
        setRagBackend(status.backend);
      })
      .catch(() => {});

    void refreshConversations();
    return () => {
      active = false;
    };
  }, [refreshConversations]);

  const activeResume = React.useMemo(
    () => resumes.find((item) => item.id === selectedResumeId) ?? resumes[0] ?? null,
    [resumes, selectedResumeId],
  );

  React.useEffect(() => {
    const container = scrollRef.current;
    if (!container) return;
    if (typeof container.scrollTo === "function") {
      container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, [messages, sending]);

  const openConversation = async (conversationId: string) => {
    if (sending) return;
    setLoadingThread(true);
    setError(null);
    try {
      const detail = await fetchConversationDetail(conversationId);
      setActiveConversationId(detail.id);
      setMessages(detail.messages.length > 0 ? detail.messages : [INITIAL_MESSAGE]);
      const lastAssistant = [...detail.messages].reverse().find((m) => m.role === "assistant");
      if (lastAssistant?.mode === "ai" || lastAssistant?.mode === "guided") {
        setMode(lastAssistant.mode);
      }
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setLoadingThread(false);
    }
  };

  const handleDeleteConversation = async (
    event: React.MouseEvent,
    conversationId: string,
  ) => {
    event.stopPropagation();
    try {
      await deleteConversation(conversationId);
      setConversations((prev) => prev.filter((item) => item.id !== conversationId));
      if (activeConversationId === conversationId) {
        resetConversation();
      }
    } catch (err) {
      setError(getApiErrorMessage(err));
    }
  };

  const handleReindexRag = async () => {
    setReindexing(true);
    setError(null);
    try {
      const res = await reindexRag();
      setRagBackend(res.backend);
      setRagStatus((prev) =>
        prev
          ? {
              ...prev,
              backend: res.backend,
              embedding_provider: res.embedding_provider,
              embedding_model: res.embedding_model,
              indexed_chunks: res.indexed_chunks,
            }
          : {
              backend: res.backend,
              pgvector_available: res.backend === "pgvector",
              embedding_provider: res.embedding_provider,
              embedding_model: res.embedding_model,
              embedding_dimensions: 256,
              indexed_chunks: res.indexed_chunks,
            },
      );
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setReindexing(false);
    }
  };

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text || sending) return;

    const history = messages.slice(-12).map(({ role, content }) => ({ role, content }));
    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(nextMessages);
    setInput("");
    setError(null);
    setSending(true);

    const controller = new AbortController();
    abortRef.current = controller;
    let streamedStarted = false;
    let streamSources: SourceReference[] = [];

    try {
      const response = await streamAssistantChat(
        {
          message: text,
          history,
          conversation_id: activeConversationId,
          use_rag: true,
          context: {
            target_role: profile?.target_role || null,
            skills: profile?.skills ?? [],
            recent_resume_score: activeResume?.ats_score ?? null,
            resume_id: activeResume?.id ?? null,
            job_id: selectedJobId || null,
            job_title: jobTitle.trim() || null,
            job_description: jobDescription.trim() || null,
          },
        },
        {
          signal: controller.signal,
          onMeta: (meta) => {
            setMode(meta.mode);
            if (meta.rag_backend) setRagBackend(meta.rag_backend);
            if (meta.conversation_id) setActiveConversationId(meta.conversation_id);
            if (meta.sources?.length) streamSources = meta.sources;
            if (meta.suggested_prompts.length) setSuggested(meta.suggested_prompts);
          },
          onDelta: (delta) => {
            if (!streamedStarted) {
              streamedStarted = true;
              setMessages([
                ...nextMessages,
                { role: "assistant", content: delta, sources: streamSources },
              ]);
              return;
            }
            setMessages((prev) => {
              const copy = [...prev];
              const last = copy[copy.length - 1];
              if (last && last.role === "assistant") {
                copy[copy.length - 1] = {
                  ...last,
                  content: last.content + delta,
                  sources: streamSources.length ? streamSources : last.sources,
                };
              }
              return copy;
            });
          },
        },
      );
      setMessages([
        ...nextMessages,
        {
          role: "assistant",
          content: response.reply,
          mode: response.mode,
          model: response.model,
          sources: response.sources ?? streamSources,
          usage: response.usage ?? null,
        },
      ]);
      setMode(response.mode);
      if (response.rag_backend) setRagBackend(response.rag_backend);
      if (response.conversation_id) {
        setActiveConversationId(response.conversation_id);
        void refreshConversations();
      }
      if (response.suggested_prompts.length) setSuggested(response.suggested_prompts);
    } catch (err) {
      if ((err as { name?: string })?.name !== "AbortError") {
        setError(getApiErrorMessage(err));
      }
    } finally {
      abortRef.current = null;
      setSending(false);
      textareaRef.current?.focus();
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(input);
    }
  };

  const resetConversation = () => {
    abortRef.current?.abort();
    setActiveConversationId(null);
    setMessages([INITIAL_MESSAGE]);
    setMode(null);
    setError(null);
    setSuggested(STARTER_PROMPTS);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Career Assistant"
        description="RAG-grounded career coaching, persistent conversation history, and truthful resume section improvement."
        action={
          <div className="flex flex-wrap items-center gap-2">
            {ragBackend && (
              <Badge variant="outline">
                <Database className="h-3 w-3" />
                RAG: {ragBackend === "pgvector" ? "pgvector" : ragBackend}
              </Badge>
            )}
            {mode && (
              <Badge variant={mode === "ai" ? "success" : "secondary"}>
                <Sparkles className="h-3 w-3" />
                {mode === "ai" ? "AI model" : "Guided mode"}
              </Badge>
            )}
            <Button variant="outline" onClick={resetConversation} disabled={sending}>
              <RotateCcw className="h-4 w-4" /> New chat
            </Button>
          </div>
        }
      />

      <Tabs defaultValue="chat" className="space-y-4">
        <TabsList>
          <TabsTrigger value="chat" className="gap-1.5">
            <MessageSquareText className="h-4 w-4" /> Career Chat
          </TabsTrigger>
          <TabsTrigger value="improver" className="gap-1.5">
            <Wand2 className="h-4 w-4" /> Resume Improver
          </TabsTrigger>
        </TabsList>

        <TabsContent value="chat" className="space-y-4">
          <div className="grid gap-4 xl:grid-cols-[240px_1fr_300px] lg:grid-cols-[1fr_300px]">
            {/* Conversation history sidebar */}
            <Card className="hidden h-[680px] flex-col overflow-hidden xl:flex">
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-sm">Conversations</CardTitle>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7"
                    onClick={resetConversation}
                    aria-label="Start new conversation"
                  >
                    <MessageSquarePlus className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="flex-1 space-y-1.5 overflow-y-auto px-3 pb-3">
                {loadingConversations && conversations.length === 0 && (
                  <p className="px-2 py-4 text-center text-xs text-muted-foreground">
                    Loading history...
                  </p>
                )}
                {!loadingConversations && conversations.length === 0 && (
                  <p className="px-2 py-4 text-center text-xs text-muted-foreground">
                    No saved chats yet. Send a message to start a thread.
                  </p>
                )}
                {conversations.map((conv) => {
                  const isActive = conv.id === activeConversationId;
                  return (
                    <div
                      key={conv.id}
                      role="button"
                      tabIndex={0}
                      onClick={() => void openConversation(conv.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          void openConversation(conv.id);
                        }
                      }}
                      className={cn(
                        "group flex cursor-pointer items-start justify-between gap-1 rounded-lg border p-2.5 text-left text-xs transition-colors",
                        isActive
                          ? "border-primary/40 bg-accent"
                          : "border-transparent hover:border-border hover:bg-muted/50",
                      )}
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-medium text-foreground">{conv.title}</p>
                        <p className="mt-0.5 text-[10px] text-muted-foreground">
                          {conv.message_count} msgs · {formatDate(conv.last_message_at)}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => void handleDeleteConversation(e, conv.id)}
                        className="rounded p-1 text-muted-foreground opacity-60 transition hover:bg-destructive/10 hover:text-destructive group-hover:opacity-100"
                        aria-label={`Delete conversation ${conv.title}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })}
              </CardContent>
            </Card>

            {/* Main chat panel */}
            <Card className="flex h-[680px] flex-col overflow-hidden">
              <div ref={scrollRef} className="flex-1 space-y-5 overflow-y-auto p-4 sm:p-6">
                {loadingThread ? (
                  <div className="flex h-full items-center justify-center gap-2 text-sm text-muted-foreground">
                    <Loader2 className="h-4 w-4 animate-spin" /> Loading conversation...
                  </div>
                ) : (
                  messages.map((message, index) => (
                    <MessageBubble key={message.id ?? index} message={message} />
                  ))
                )}

                {sending && messages[messages.length - 1]?.role === "user" && (
                  <div className="flex gap-3">
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-violet-600 text-white">
                      <Bot className="h-4 w-4" />
                    </div>
                    <div className="flex items-center gap-2 rounded-2xl rounded-tl-sm border bg-card px-4 py-3 text-sm text-muted-foreground">
                      <Loader2 className="h-4 w-4 animate-spin" /> Retrieving career context &amp;
                      generating reply...
                    </div>
                  </div>
                )}
              </div>

              <div className="border-t p-3 sm:p-4">
                {error && (
                  <Alert variant="destructive" className="mb-3">
                    <AlertCircle className="h-4 w-4" />
                    <AlertTitle>Message not sent</AlertTitle>
                    <AlertDescription>{error}</AlertDescription>
                  </Alert>
                )}
                <div className="flex items-end gap-2">
                  <Textarea
                    ref={textareaRef}
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Ask about your ATS score, missing skills, jobs, projects, interviews, or study schedule..."
                    className="min-h-[52px] max-h-40 resize-none"
                    rows={2}
                    disabled={sending}
                    aria-label="Message the career assistant"
                  />
                  {sending ? (
                    <Button
                      size="icon"
                      variant="outline"
                      className="h-[52px] w-[52px] shrink-0"
                      onClick={() => abortRef.current?.abort()}
                      aria-label="Stop generating"
                    >
                      <Square className="h-4 w-4" />
                    </Button>
                  ) : (
                    <Button
                      size="icon"
                      className="h-[52px] w-[52px] shrink-0"
                      onClick={() => void send(input)}
                      disabled={!input.trim()}
                      aria-label="Send message"
                    >
                      <ArrowUp className="h-5 w-5" />
                    </Button>
                  )}
                </div>
                <p className="mt-2 text-[11px] text-muted-foreground">
                  Enter to send, Shift + Enter for a new line. {DISCLAIMER}
                </p>
              </div>
            </Card>

            {/* Context & suggested prompts panel */}
            <div className="space-y-4">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="text-base">Career &amp; RAG Context</CardTitle>
                  <CardDescription>
                    Sources indexed for personalized retrieval.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">Target role</span>
                    <span className="max-w-[60%] truncate text-right font-medium">
                      {profile?.target_role || "Not set"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-muted-foreground">Profile skills</span>
                    <span className="font-medium">{profile?.skills.length ?? 0}</span>
                  </div>

                  {ragStatus && (
                    <div className="flex items-center justify-between gap-2 rounded-md bg-muted/50 px-2.5 py-2 text-xs">
                      <div>
                        <p className="font-medium text-foreground">
                          {ragStatus.indexed_chunks} RAG chunks indexed
                        </p>
                        <p className="text-[10px] text-muted-foreground">
                          {ragStatus.embedding_provider} · {ragStatus.backend}
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-7 w-7"
                        onClick={() => void handleReindexRag()}
                        disabled={reindexing}
                        aria-label="Rebuild RAG index"
                      >
                        <RefreshCw className={cn("h-3.5 w-3.5", reindexing && "animate-spin")} />
                      </Button>
                    </div>
                  )}

                  <div className="space-y-1.5">
                    <Label htmlFor="assistant-resume">Active resume</Label>
                    {resumes.length > 0 ? (
                      <Select
                        id="assistant-resume"
                        value={activeResume?.id ?? ""}
                        onChange={(event) => setSelectedResumeId(event.target.value)}
                      >
                        {resumes.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.filename} ({item.ats_score}/100)
                          </option>
                        ))}
                      </Select>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        No uploaded resume yet.{" "}
                        <Link to="/app/resume" className="text-primary underline">
                          Upload one
                        </Link>
                      </p>
                    )}
                  </div>

                  {contextJobs.length > 0 && (
                    <div className="space-y-1.5">
                      <Label htmlFor="assistant-job-select">Compare against job</Label>
                      <Select
                        id="assistant-job-select"
                        value={selectedJobId}
                        onChange={(event) => setSelectedJobId(event.target.value)}
                      >
                        <option value="">None selected</option>
                        {contextJobs.map((job) => (
                          <option key={job.id} value={job.id}>
                            {job.title} @ {job.company} ({job.source_tag})
                          </option>
                        ))}
                      </Select>
                    </div>
                  )}

                  <div className="space-y-1.5 pt-1">
                    <Label htmlFor="assistant-job-title">Job title (optional)</Label>
                    <Input
                      id="assistant-job-title"
                      placeholder="e.g. Junior Backend Engineer"
                      value={jobTitle}
                      onChange={(event) => setJobTitle(event.target.value)}
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="assistant-jd">Job description (optional)</Label>
                    <Textarea
                      id="assistant-jd"
                      rows={3}
                      placeholder="Paste the job description to compare requirements against your resume..."
                      value={jobDescription}
                      onChange={(event) => setJobDescription(event.target.value)}
                    />
                  </div>

                  <Button asChild variant="outline" size="sm" className="w-full">
                    <Link to="/app/settings">Update profile</Link>
                  </Button>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-base">Try asking</CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  {suggested.slice(0, 6).map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void send(prompt)}
                      disabled={sending}
                      className="w-full rounded-lg border bg-background px-3 py-2 text-left text-xs leading-relaxed transition-colors hover:border-primary/40 hover:bg-accent disabled:opacity-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </CardContent>
              </Card>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="improver">
          <ResumeImproverTab
            targetRole={profile?.target_role || ""}
            contextJobs={contextJobs}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}
