import {
  ArrowRight,
  BarChart3,
  BotMessageSquare,
  BriefcaseBusiness,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  Compass,
  FileSearch,
  Map,
  Radar,
  ShieldCheck,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";

import { BrandMark } from "@/components/brand-mark";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/providers/auth-provider";

const FEATURES = [
  {
    icon: FileSearch,
    title: "Resume Analyzer",
    description:
      "Upload a PDF or DOCX and get an ATS-style score, section checks, missing keywords and prioritized fixes.",
    tone: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400",
  },
  {
    icon: BriefcaseBusiness,
    title: "Job Matches",
    description:
      "See curated roles ranked against your actual skills, with matched strengths and honest gaps for each role.",
    tone: "bg-sky-500/10 text-sky-600 dark:text-sky-400",
  },
  {
    icon: Radar,
    title: "Skill Gap Analysis",
    description:
      "Pick a target role and discover exactly which core skills, advanced skills and tools are missing.",
    tone: "bg-amber-500/10 text-amber-600 dark:text-amber-400",
  },
  {
    icon: Map,
    title: "Learning Roadmap",
    description:
      "Turn gaps into a staged plan with tasks, resources and progress tracking — not an endless course list.",
    tone: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
  },
  {
    icon: BotMessageSquare,
    title: "AI Career Assistant",
    description:
      "Ask about resumes, interviews, negotiation or weekly planning and get grounded, actionable guidance.",
    tone: "bg-violet-500/10 text-violet-600 dark:text-violet-400",
  },
  {
    icon: BarChart3,
    title: "Progress & Calendar",
    description:
      "Schedule learning blocks, application deadlines and interviews, then track your momentum over time.",
    tone: "bg-fuchsia-500/10 text-fuchsia-600 dark:text-fuchsia-400",
  },
];

const STEPS = [
  {
    number: "01",
    title: "Create your profile",
    description: "Add your target role, current skills and a short headline. Takes two minutes.",
  },
  {
    number: "02",
    title: "See where you stand",
    description: "Analyze your resume and compare your skills against real role requirements.",
  },
  {
    number: "03",
    title: "Follow the plan",
    description: "Generate a roadmap, schedule the work and track progress week by week.",
  },
];

const FAQS = [
  {
    question: "Is this a job board?",
    answer:
      "No. Job Matches uses a curated catalogue of sample roles to show how your skills compare. It is designed for practice and planning, not live applications.",
  },
  {
    question: "Do I need to pay for an AI API?",
    answer:
      "No. The career assistant works out of the box with a deterministic guidance engine. If you configure a Groq API key on the backend, it can use an LLM instead.",
  },
  {
    question: "Where is my data stored?",
    answer:
      "Authentication is handled by Supabase. Profiles, resumes, roadmaps and calendar events are stored in your own Neon PostgreSQL database through the FastAPI backend.",
  },
  {
    question: "Is my resume uploaded to a third party?",
    answer:
      "No. The backend extracts text from your file and runs the analysis itself. The file is not sent to an external service.",
  },
];

function ProductPreview() {
  return (
    <div className="relative mx-auto mt-14 max-w-5xl animate-fade-up">
      <div className="absolute -inset-x-10 -top-8 h-40 rounded-full bg-gradient-to-r from-indigo-500/20 via-violet-500/20 to-fuchsia-500/20 blur-3xl" />

      <div className="relative overflow-hidden rounded-2xl border bg-card shadow-2xl shadow-indigo-950/10">
        <div className="flex items-center gap-2 border-b bg-muted/40 px-4 py-2.5">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
          <div className="mx-auto hidden rounded-md border bg-background px-3 py-1 text-[10px] text-muted-foreground sm:block">
            app.aicareercompass.com/dashboard
          </div>
        </div>

        <div className="grid md:grid-cols-[176px_1fr]">
          <div className="hidden border-r bg-muted/20 p-3 md:block">
            <div className="flex items-center gap-2 px-2 py-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-md bg-gradient-to-br from-indigo-600 to-violet-600 text-white">
                <Compass className="h-3.5 w-3.5" />
              </span>
              <span className="text-[11px] font-semibold">Career Compass</span>
            </div>
            <div className="mt-3 space-y-1">
              {[
                ["Dashboard", true],
                ["Resume Analyzer", false],
                ["Job Matches", false],
                ["Skill Gaps", false],
                ["Roadmap", false],
                ["Calendar", false],
              ].map(([label, active]) => (
                <div
                  key={String(label)}
                  className={`rounded-md px-2 py-1.5 text-[10px] ${
                    active
                      ? "bg-primary/10 font-medium text-primary"
                      : "text-muted-foreground"
                  }`}
                >
                  {label}
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-3 p-4 sm:p-5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold sm:text-sm">Good morning, Anish</p>
                <p className="text-[10px] text-muted-foreground">Here is your next best step.</p>
              </div>
              <Badge variant="success" className="text-[9px]">
                Profile 82%
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                ["Profile", "82%", "indigo"],
                ["Skills", "12", "emerald"],
                ["ATS score", "84", "amber"],
                ["Roadmap", "46%", "violet"],
              ].map(([label, value, tone]) => (
                <div key={label} className="rounded-lg border bg-background p-2.5">
                  <p className="text-[9px] text-muted-foreground">{label}</p>
                  <p
                    className={`mt-0.5 text-base font-semibold ${
                      tone === "indigo"
                        ? "text-indigo-600 dark:text-indigo-400"
                        : tone === "emerald"
                          ? "text-emerald-600 dark:text-emerald-400"
                          : tone === "amber"
                            ? "text-amber-600 dark:text-amber-400"
                            : "text-violet-600 dark:text-violet-400"
                    }`}
                  >
                    {value}
                  </p>
                </div>
              ))}
            </div>

            <div className="grid gap-2 sm:grid-cols-[1.2fr_1fr]">
              <div className="rounded-lg border bg-background p-3">
                <div className="flex items-center justify-between">
                  <p className="text-[10px] font-medium">Weekly momentum</p>
                  <TrendingUp className="h-3 w-3 text-emerald-500" />
                </div>
                <div className="mt-3 flex h-16 items-end gap-1.5">
                  {[35, 55, 42, 70, 58, 82, 66, 90, 74, 96, 80, 100].map((height, index) => (
                    <div
                      key={index}
                      className="flex-1 rounded-sm bg-gradient-to-t from-indigo-500/30 to-violet-500"
                      style={{ height: `${height}%` }}
                    />
                  ))}
                </div>
              </div>
              <div className="rounded-lg border bg-background p-3">
                <p className="text-[10px] font-medium">Top match</p>
                <p className="mt-2 text-xs font-semibold">Frontend Engineer</p>
                <p className="text-[9px] text-muted-foreground">Northwind Labs · Remote</p>
                <div className="mt-2 flex items-center gap-2">
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                    <div className="h-full w-[86%] rounded-full bg-emerald-500" />
                  </div>
                  <span className="text-[9px] font-semibold text-emerald-600">86%</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {["React", "TypeScript", "Testing"].map((skill) => (
                    <span
                      key={skill}
                      className="rounded-full bg-muted px-1.5 py-0.5 text-[8px] text-muted-foreground"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="absolute -right-4 top-24 hidden w-40 rotate-2 rounded-xl border bg-card p-3 shadow-xl sm:block">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-600">
            <CheckCircle2 className="h-4 w-4" />
          </span>
          <div>
            <p className="text-[10px] font-semibold">Resume score</p>
            <p className="text-[9px] text-muted-foreground">Up 14 points</p>
          </div>
        </div>
      </div>

      <div className="absolute -left-5 bottom-16 hidden w-44 -rotate-2 rounded-xl border bg-card p-3 shadow-xl sm:block">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-600">
            <Target className="h-4 w-4" />
          </span>
          <div>
            <p className="text-[10px] font-semibold">Next skill</p>
            <p className="text-[9px] text-muted-foreground">Testing &amp; accessibility</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function LandingPage() {
  const { session } = useAuth();

  return (
    <div className="min-h-screen overflow-x-hidden bg-background">
      <header className="sticky top-0 z-40 border-b bg-background/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <BrandMark />
          <nav className="hidden items-center gap-7 text-sm font-medium text-muted-foreground md:flex">
            <a href="#features" className="transition-colors hover:text-foreground">
              Features
            </a>
            <a href="#how-it-works" className="transition-colors hover:text-foreground">
              How it works
            </a>
            <a href="#faq" className="transition-colors hover:text-foreground">
              FAQ
            </a>
          </nav>
          <div className="flex items-center gap-2">
            {session ? (
              <Button asChild>
                <Link to="/app/dashboard">
                  Open dashboard <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            ) : (
              <>
                <Button variant="ghost" asChild className="hidden sm:inline-flex">
                  <Link to="/login">Sign in</Link>
                </Button>
                <Button asChild>
                  <Link to="/register">
                    Get started <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        <section className="relative">
          <div className="absolute inset-0 bg-grid-pattern" />
          <div className="absolute left-1/2 top-0 h-[420px] w-[720px] -translate-x-1/2 rounded-full bg-gradient-to-r from-indigo-500/15 via-violet-500/15 to-fuchsia-500/10 blur-3xl" />
          <div className="relative mx-auto max-w-7xl px-4 pb-10 pt-16 sm:px-6 sm:pt-24 lg:px-8">
            <div className="mx-auto max-w-3xl text-center">
              <Badge className="mb-5 gap-1.5 border-primary/20 bg-primary/5 px-3 py-1 text-xs">
                <Sparkles className="h-3.5 w-3.5" />
                AI-powered career guidance
              </Badge>
              <h1 className="text-balance text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-6xl">
                Your career direction, <span className="text-gradient">made clear.</span>
              </h1>
              <p className="mx-auto mt-5 max-w-2xl text-pretty text-base leading-relaxed text-muted-foreground sm:text-lg">
                AI Career Compass turns your resume, skills and target role into a practical plan:
                what to improve, what to learn and what to do next week.
              </p>
              <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
                <Button size="lg" asChild className="w-full sm:w-auto">
                  <Link to={session ? "/app/dashboard" : "/register"}>
                    {session ? "Go to dashboard" : "Start building your plan"}
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </Button>
                <Button size="lg" variant="outline" asChild className="w-full sm:w-auto">
                  <a href="#how-it-works">See how it works</a>
                </Button>
              </div>
              <div className="mt-6 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Free to self-host
                </span>
                <span className="flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                  Your data stays in your database
                </span>
                <span className="flex items-center gap-1.5">
                  <Sparkles className="h-3.5 w-3.5 text-indigo-500" />
                  Guided or LLM-powered
                </span>
              </div>
            </div>

            <ProductPreview />
          </div>
        </section>

        <section className="border-y bg-muted/30">
          <div className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-4 py-10 sm:px-6 md:grid-cols-4 lg:px-8">
            {[
              ["11", "integrated workspace pages"],
              ["8", "career tracks with skill maps"],
              ["70+", "curated learning resources"],
              ["1", "clear next step at a time"],
            ].map(([value, label]) => (
              <div key={label} className="text-center">
                <p className="text-3xl font-semibold tracking-tight">{value}</p>
                <p className="mt-1 text-xs text-muted-foreground sm:text-sm">{label}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="features" className="mx-auto max-w-7xl scroll-mt-20 px-4 py-20 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-semibold text-primary">Everything in one workspace</p>
            <h2 className="mt-2 text-balance text-3xl font-semibold tracking-tight sm:text-4xl">
              From “I don’t know where to start” to a weekly plan
            </h2>
            <p className="mt-4 text-pretty text-sm leading-relaxed text-muted-foreground sm:text-base">
              Each tool builds on the last. Your profile powers your matches, your matches inform
              your skill gaps, and your gaps become a roadmap.
            </p>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feature) => (
              <div
                key={feature.title}
                className="group rounded-2xl border bg-card p-6 shadow-soft transition-all duration-300 hover:-translate-y-1 hover:border-primary/30 hover:shadow-glow"
              >
                <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${feature.tone}`}>
                  <feature.icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold">{feature.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="scroll-mt-20 border-y bg-muted/30 py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mx-auto max-w-2xl text-center">
              <p className="text-sm font-semibold text-primary">Three steps</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">
                A loop you can actually keep up with
              </h2>
            </div>
            <div className="mt-12 grid gap-6 md:grid-cols-3">
              {STEPS.map((step, index) => (
                <div key={step.number} className="relative">
                  <div className="rounded-2xl border bg-card p-6">
                    <span className="text-4xl font-semibold tracking-tight text-primary/20">
                      {step.number}
                    </span>
                    <h3 className="mt-3 text-lg font-semibold">{step.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                      {step.description}
                    </p>
                  </div>
                  {index < STEPS.length - 1 && (
                    <ArrowRight className="absolute -right-5 top-1/2 hidden h-5 w-5 -translate-y-1/2 text-muted-foreground/40 md:block" />
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="grid items-center gap-10 lg:grid-cols-2">
            <div>
              <p className="text-sm font-semibold text-primary">Not another course platform</p>
              <h2 className="mt-2 text-balance text-3xl font-semibold tracking-tight sm:text-4xl">
                Guidance that respects your time and your context
              </h2>
              <p className="mt-4 text-pretty text-sm leading-relaxed text-muted-foreground sm:text-base">
                Most platforms give you a list. AI Career Compass gives you a sequence: the highest
                leverage skill, the smallest useful project, and the moment to update your resume.
              </p>
              <div className="mt-6 space-y-3">
                {[
                  "Skill matching uses canonical skill names, not keyword soup.",
                  "Roadmaps adapt to the hours you actually have per week.",
                  "Calendar and progress tools turn plans into a habit.",
                ].map((item) => (
                  <div key={item} className="flex items-start gap-3">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                    <p className="text-sm text-muted-foreground">{item}</p>
                  </div>
                ))}
              </div>
              <Button className="mt-7" asChild>
                <Link to={session ? "/app/dashboard" : "/register"}>
                  {session ? "Return to your workspace" : "Create your free account"}
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </div>

            <div className="relative">
              <div className="absolute -inset-4 rounded-3xl bg-gradient-to-br from-indigo-500/10 to-fuchsia-500/10 blur-2xl" />
              <div className="relative grid gap-3 sm:grid-cols-2">
                {[
                  {
                    icon: Target,
                    title: "Readiness score",
                    value: "68%",
                    note: "Frontend Developer",
                    tone: "text-indigo-600 dark:text-indigo-400",
                  },
                  {
                    icon: TrendingUp,
                    title: "Resume trend",
                    value: "+14",
                    note: "points in 3 uploads",
                    tone: "text-emerald-600 dark:text-emerald-400",
                  },
                  {
                    icon: CalendarDays,
                    title: "This week",
                    value: "4",
                    note: "focused sessions",
                    tone: "text-amber-600 dark:text-amber-400",
                  },
                  {
                    icon: Compass,
                    title: "Next milestone",
                    value: "Project",
                    note: "ship a tested React app",
                    tone: "text-violet-600 dark:text-violet-400",
                  },
                ].map((item) => (
                  <div key={item.title} className="rounded-2xl border bg-card p-5 shadow-soft">
                    <item.icon className={`h-5 w-5 ${item.tone}`} />
                    <p className="mt-3 text-xs text-muted-foreground">{item.title}</p>
                    <p className="mt-1 text-2xl font-semibold tracking-tight">{item.value}</p>
                    <p className="mt-0.5 text-xs text-muted-foreground">{item.note}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="faq" className="scroll-mt-20 border-t bg-muted/30 py-20">
          <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
            <div className="text-center">
              <p className="text-sm font-semibold text-primary">FAQ</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight">Questions, answered</h2>
            </div>
            <div className="mt-10 space-y-3">
              {FAQS.map((faq) => (
                <details
                  key={faq.question}
                  className="group rounded-xl border bg-card px-5 py-4 [&_summary::-webkit-details-marker]:hidden"
                >
                  <summary className="flex cursor-pointer items-center justify-between gap-4 text-sm font-medium">
                    {faq.question}
                    <ChevronDown className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
                  </summary>
                  <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{faq.answer}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="relative overflow-hidden py-20">
          <div className="absolute inset-0 bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600" />
          <div className="absolute inset-0 bg-grid-pattern opacity-10" />
          <div className="relative mx-auto max-w-3xl px-4 text-center text-white sm:px-6">
            <h2 className="text-balance text-3xl font-semibold tracking-tight sm:text-4xl">
              Your next move is closer than it feels.
            </h2>
            <p className="mx-auto mt-4 max-w-xl text-pretty text-sm leading-relaxed text-white/80 sm:text-base">
              Create your profile, run one resume analysis and leave with a focused plan for the
              week.
            </p>
            <div className="mt-7 flex flex-col justify-center gap-3 sm:flex-row">
              <Button size="lg" asChild className="bg-white text-slate-900 hover:bg-white/90">
                <Link to={session ? "/app/dashboard" : "/register"}>
                  {session ? "Open dashboard" : "Get started free"}
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
              {!session && (
                <Button
                  size="lg"
                  variant="outline"
                  asChild
                  className="border-white/30 bg-white/5 text-white hover:bg-white/10 hover:text-white"
                >
                  <Link to="/login">I already have an account</Link>
                </Button>
              )}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t bg-background">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between lg:px-8">
          <div className="space-y-2">
            <BrandMark />
            <p className="max-w-sm text-xs leading-relaxed text-muted-foreground">
              Career clarity for students, switchers and early-career professionals. Built with
              React, FastAPI, PostgreSQL and Supabase.
            </p>
          </div>
          <div className="flex flex-wrap gap-x-8 gap-y-3 text-sm text-muted-foreground">
            <a href="#features" className="transition-colors hover:text-foreground">
              Features
            </a>
            <a href="#how-it-works" className="transition-colors hover:text-foreground">
              How it works
            </a>
            <a href="#faq" className="transition-colors hover:text-foreground">
              FAQ
            </a>
            <Link to="/login" className="transition-colors hover:text-foreground">
              Sign in
            </Link>
            <Link to="/register" className="transition-colors hover:text-foreground">
              Create account
            </Link>
          </div>
        </div>
        <div className="border-t px-4 py-4 text-center text-xs text-muted-foreground">
          © {new Date().getFullYear()} AI Career Compass. Guidance is educational, not a guarantee
          of employment.
        </div>
      </footer>
    </div>
  );
}
