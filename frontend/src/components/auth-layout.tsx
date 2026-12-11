import type { ReactNode } from "react";
import { ArrowLeft, CheckCircle2, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

import { BrandMark } from "@/components/brand-mark";

const BENEFITS = [
  "ATS-style resume scoring with specific fixes",
  "Job matches explained by skills you have and gaps to close",
  "A learning roadmap that turns intent into weekly action",
];

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="flex flex-col px-5 py-6 sm:px-10 sm:py-8">
        <div className="flex items-center justify-between">
          <BrandMark />
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Home
          </Link>
        </div>

        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-10">
          <div className="mb-7 space-y-2">
            <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
            <p className="text-sm leading-relaxed text-muted-foreground">{subtitle}</p>
          </div>
          {children}
          {footer && <div className="mt-6 text-sm text-muted-foreground">{footer}</div>}
        </div>

        <p className="text-xs text-muted-foreground">
          © {new Date().getFullYear()} AI Career Compass
        </p>
      </div>

      <aside className="relative hidden overflow-hidden bg-slate-950 p-10 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 bg-grid-pattern opacity-20" />
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-indigo-600/30 blur-3xl" />
        <div className="absolute -bottom-32 -left-24 h-96 w-96 rounded-full bg-fuchsia-600/20 blur-3xl" />

        <div className="relative z-10 flex items-center gap-2 text-sm font-medium text-white/80">
          <Sparkles className="h-4 w-4 text-indigo-300" />
          AI-powered career guidance
        </div>

        <div className="relative z-10 mx-auto w-full max-w-md space-y-8">
          <div className="space-y-4">
            <h2 className="text-balance text-4xl font-semibold leading-tight">
              Know exactly what to do next in your career.
            </h2>
            <p className="text-pretty text-sm leading-relaxed text-white/65">
              Bring your resume, target role and current skills. Get a clear plan for the next
              week — not generic advice.
            </p>
          </div>

          <div className="space-y-3">
            {BENEFITS.map((benefit) => (
              <div
                key={benefit}
                className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3.5 backdrop-blur"
              >
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                <p className="text-sm leading-relaxed text-white/80">{benefit}</p>
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur">
            <div className="flex items-center justify-between text-xs text-white/60">
              <span>Skill readiness</span>
              <span>Frontend Developer</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10">
              <div className="h-full w-2/3 rounded-full bg-gradient-to-r from-indigo-400 to-violet-400" />
            </div>
            <div className="mt-4 grid grid-cols-3 gap-2 text-center">
              {[
                ["React", "Strong"],
                ["TypeScript", "Growing"],
                ["Testing", "Next"],
              ].map(([skill, status]) => (
                <div key={skill} className="rounded-lg bg-white/5 px-2 py-2">
                  <p className="text-[11px] font-medium">{skill}</p>
                  <p className="text-[10px] text-white/50">{status}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <p className="relative z-10 text-xs text-white/40">
          Built for students, career switchers and early-career professionals.
        </p>
      </aside>
    </div>
  );
}
