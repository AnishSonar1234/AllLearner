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
import { Textarea } from "@/components/ui/textarea";
import { useDocumentTitle } from "@/hooks/use-document-title";
import { fetchResumeHistory, streamAssistantChat } from "@/lib/career-api";
import { getApiErrorMessage } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { useProfile } from "@/providers/profile-provider";
import type { ChatMessage } from "@/types";

const INITIAL_MESSAGE: ChatMessage = {
  role: "assistant",
  content:
    "Hi! I'm your career compass. Ask me about your resume, skills to learn next, a job-search plan or interview preparation.\n\nI use your profile, target role and latest resume score to keep advice practical — not generic.",
};

const STARTER_PROMPTS = [
  "How can I improve my resume for my target role?",
  "What skills should I learn next?",
  "Build me a 4-week job search plan",
  "How should I prepare for interviews?",
];

const DISCLAIMER =
  "Guidance is educational and based on your profile. It is not a guarantee of employment, salary or hiring outcomes.";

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
          "max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed",
          isUser
            ? "rounded-tr-sm bg-primary text-primary-foreground"
            : "rounded-tl-sm border bg-card",
        )}
      >
        {message.content}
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
  const [resumeScore, setResumeScore] = React.useState<number | null>(null);
  const [resumeAt, setResumeAt] = React.useState<string | null>(null);
  const scrollRef = React.useRef<HTMLDivElement>(null);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => () => abortRef.current?.abort(), []);

  React.useEffect(() => {
    let active = true;
    fetchResumeHistory()
      .then((response) => {
        if (!active) return;
        const latest = response.items[0];
        if (latest) {
          setResumeScore(latest.ats_score);
          setResumeAt(latest.created_at);
        }
      })
      .catch(() => {
        /* Context is optional — chat still works without it. */
      });
    return () => {
      active = false;
    };
  }, []);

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
            recent_resume_score: resumeScore,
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
        description="A pragmatic coach for resumes, skills, job search and interviews — grounded in your profile."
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

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <Card className="flex h-[640px] flex-col overflow-hidden">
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
                  <Loader2 className="h-4 w-4 animate-spin" /> Thinking through your question...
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
                placeholder="Ask about your resume, skills, interviews or next steps..."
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
              <CardTitle className="text-base">Your context</CardTitle>
              <CardDescription>What the assistant knows about you.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted-foreground">Target role</span>
                <span className="max-w-[60%] truncate text-right font-medium">
                  {profile?.target_role || "Not set"}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted-foreground">Skills</span>
                <span className="font-medium">{profile?.skills.length ?? 0}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted-foreground">Latest resume</span>
                <span className="font-medium">
                  {resumeScore !== null ? `${resumeScore}/100` : "None"}
                </span>
              </div>
              {resumeAt && (
                <p className="text-xs text-muted-foreground">
                  Last analysed {formatDate(resumeAt)}
                </p>
              )}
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
