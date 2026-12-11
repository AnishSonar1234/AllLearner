import { Sparkles } from "lucide-react";
import { Link, NavLink } from "react-router-dom";

import { BrandMark } from "@/components/brand-mark";
import { APP_NAV } from "@/config/navigation";
import { cn } from "@/lib/utils";

const SECTIONS = [
  {
    label: "Overview",
    items: APP_NAV.filter((item) => ["/app/dashboard", "/app/progress"].includes(item.href)),
  },
  {
    label: "Career tools",
    items: APP_NAV.filter((item) =>
      ["/app/resume", "/app/jobs", "/app/assistant", "/app/skill-gap", "/app/roadmap", "/app/calendar"].includes(
        item.href,
      ),
    ),
  },
  {
    label: "Account",
    items: APP_NAV.filter((item) => item.href === "/app/settings"),
  },
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col bg-card">
      <div className="flex h-16 shrink-0 items-center border-b px-5">
        <BrandMark to="/app/dashboard" />
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5" aria-label="Main navigation">
        {SECTIONS.map((section) => (
          <div key={section.label} className="space-y-1">
            <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              {section.label}
            </p>
            {section.items.map((item) => (
              <NavLink
                key={item.href}
                to={item.href}
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-primary/10 text-primary"
                      : "text-muted-foreground hover:bg-accent hover:text-foreground",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <item.icon className="h-4 w-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                    {isActive && <span className="ml-auto h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />}
                  </>
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>

      <div className="border-t p-3">
        <div className="relative overflow-hidden rounded-xl bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600 p-4 text-white shadow-lg shadow-indigo-600/20">
          <div className="absolute -right-6 -top-6 h-20 w-20 rounded-full bg-white/10 blur-xl" />
          <Sparkles className="mb-2 h-5 w-5" />
          <p className="text-sm font-semibold">Need a second opinion?</p>
          <p className="mt-1 text-xs leading-relaxed text-white/80">
            Ask the career assistant about resumes, skills or interviews.
          </p>
          <Link
            to="/app/assistant"
            onClick={onNavigate}
            className="mt-3 inline-flex items-center rounded-lg bg-white/15 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-white/25"
          >
            Start a conversation
          </Link>
        </div>
      </div>
    </div>
  );
}
