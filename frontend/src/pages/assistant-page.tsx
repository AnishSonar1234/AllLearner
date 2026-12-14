import * as React from "react";
import {
  AlertCircle,
  ArrowUp,
  Bot,
  Loader2,
  RotateCcw,
  Sparkles,
  User,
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
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { getApiErrorMessage } from "@/lib/api";
import { fetchResumeHistory, streamAssistantChat } from "@/lib/career-api";
import { cn, formatDate } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type { ChatMessage, ResumeHistoryItem } from "@/types";

const INITIAL_MESSAGE: ChatMessage = {
  role: "assistant",
  content:
    "Hi! I am your career compass. Ask me to explain your ATS score, review your resume against a job description, prioritize missing skills, or prepare for interviews.\n\nAll feedback is grounded in your uploaded resume, profile, and any job description you provide.",
};

const STARTER_PROMPTS = [
  "Explain my ATS score and how to improve my resume",
  "Review my project descriptions against my target role",
  "Compare my resume to the pasted job description",
  "How should I prepare for interviews?",
];

const DISCLAIMER =
  "Guidance is based strictly on your provided profile, resume, and job context. It does not guarantee ATS score changes, interviews, or hiring outcomes.";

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
        {isUser ? message.content : <MarkdownContent content={message.content} />}
      </div>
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
  const [suggested, setSuggested] = React.useState<string[]>(STARTER_PROMPTS);
  const [resumes, setResumes] = React.useState<ResumeHistoryItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = React.useState<string>("");
  const [jobTitle, setJobTitle] = React.useState("");
  const [jobDescription, setJobDescription] = React.useState("");
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => () => abortRef.current?.abort(), []);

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
      .catch(() => {
        /* Context is optional — chat still works without it. */
      });
    return () => {
      active = false;
    };
  }, []);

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

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text || sending) return;

    const history = messages.slice(-12);
    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: text }];
    setMessages(nextMessages);
    setInput("");
    setError(null);
    setSending(true);

    const controller = new AbortController();
    abortRef.current = controller;
    let streamedStarted = false;

    try {
      const response = await streamAssistantChat(
        {
          message: text,
          history,
          context: {
            target_role: profile?.target_role || null,
            skills: profile?.skills ?? [],
            recent_resume_score: activeResume?.ats_score ?? null,
            resume_id: activeResume?.id ?? null,
            job_title: jobTitle.trim() || null,
            job_description: jobDescription.trim() || null,
          },
        },
        {
          signal: controller.signal,
          onMeta: (meta) => {
            setMode(meta.mode);
            if (meta.suggested_prompts.length) setSuggested(meta.suggested_prompts);
          },
          onDelta: (delta) => {
            if (!streamedStarted) {
              streamedStarted = true;
              setMessages([...nextMessages, { role: "assistant", content: delta }]);
              return;
            }
            setMessages((prev) => {
              const copy = [...prev];
              const last = copy[copy.length - 1];
              if (last && last.role === "assistant") {
                copy[copy.length - 1] = { ...last, content: last.content + delta };
              }
              return copy;
            });
          },
        },
      );
      setMessages([...nextMessages, { role: "assistant", content: response.reply }]);
      setMode(response.mode);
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
    setMessages([INITIAL_MESSAGE]);
    setMode(null);
    setError(null);
    setSuggested(STARTER_PROMPTS);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Career Assistant"
        description="Evidence-based resume review, ATS score explanation, and job-specific career coaching."
        action={
          <div className="flex items-center gap-2">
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

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <Card className="flex h-[680px] flex-col overflow-hidden">
          <div ref={scrollRef} className="flex-1 space-y-5 overflow-y-auto p-4 sm:p-6">
            {messages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}

            {sending && messages[messages.length - 1]?.role === "user" && (
              <div className="flex gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-600 to-violet-600 text-white">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="flex items-center gap-2 rounded-2xl rounded-tl-sm border bg-card px-4 py-3 text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 animate-spin" /> Reviewing your resume context...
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
                placeholder="Ask about your ATS score, projects, missing skills or a job description..."
                className="min-h-[52px] max-h-40 resize-none"
                rows={2}
                disabled={sending}
                aria-label="Message the career assistant"
              />
              <Button
                size="icon"
                className="h-[52px] w-[52px] shrink-0"
                onClick={() => void send(input)}
                disabled={sending || !input.trim()}
                aria-label="Send message"
              >
                {sending ? (
                  <Loader2 className="h-5 w-5 animate-spin" />
                ) : (
                  <ArrowUp className="h-5 w-5" />
                )}
              </Button>
            </div>
            <p className="mt-2 text-[11px] text-muted-foreground">
              Enter to send, Shift + Enter for a new line. {DISCLAIMER}
            </p>
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Review Context</CardTitle>
              <CardDescription>Resume and job details used for feedback.</CardDescription>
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
              {activeResume && (
                <p className="text-xs text-muted-foreground">
                  Analysed {formatDate(activeResume.created_at)} ·{" "}
                  {activeResume.analysis.skills.detected.length} detected skills
                </p>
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
            <CardHeader>
              <CardTitle className="text-base">Try asking</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {suggested.map((prompt) => (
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
    </div>
  );
}
