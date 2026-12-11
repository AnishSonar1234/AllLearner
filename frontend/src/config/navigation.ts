export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  description?: string;
  badge?: string;
}

import type { LucideIcon } from "lucide-react";
import {
  BarChart3,
  BotMessageSquare,
  BriefcaseBusiness,
  CalendarDays,
  FileSearch,
  LayoutDashboard,
  Map,
  Radar,
  Settings,
} from "lucide-react";

export const APP_NAV: NavItem[] = [
  { label: "Dashboard", href: "/app/dashboard", icon: LayoutDashboard, description: "Overview and next steps" },
  { label: "Resume Analyzer", href: "/app/resume", icon: FileSearch, description: "ATS score and suggestions" },
  { label: "Job Matches", href: "/app/jobs", icon: BriefcaseBusiness, description: "Roles matched to your skills" },
  { label: "Career Assistant", href: "/app/assistant", icon: BotMessageSquare, description: "Personalized guidance" },
  { label: "Skill Gaps", href: "/app/skill-gap", icon: Radar, description: "See what to learn next" },
  { label: "Roadmap", href: "/app/roadmap", icon: Map, description: "A plan you can follow" },
  { label: "Calendar", href: "/app/calendar", icon: CalendarDays, description: "Schedule your growth" },
  { label: "Progress", href: "/app/progress", icon: BarChart3, description: "Track momentum" },
  { label: "Settings", href: "/app/settings", icon: Settings, description: "Profile and preferences" },
];

export function getNavItem(pathname: string): NavItem | undefined {
  return APP_NAV.find((item) => pathname === item.href || pathname.startsWith(item.href + "/"));
}
