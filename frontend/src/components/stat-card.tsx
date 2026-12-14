import type { LucideIcon } from "lucide-react";
import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function StatCard({
  title,
  value,
  description,
  icon: Icon,
  trend,
  tone = "primary",
  href,
}: {
  title: string;
  value: string | number;
  description?: string;
  icon: LucideIcon;
  trend?: string;
  tone?: "primary" | "emerald" | "amber" | "violet" | "sky";
  href?: string;
}) {
  const tones = {
    primary: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400",
    emerald: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    amber: "bg-amber-500/10 text-amber-600 dark:text-amber-400",
    violet: "bg-violet-500/10 text-violet-600 dark:text-violet-400",
    sky: "bg-sky-500/10 text-sky-600 dark:text-sky-400",
  } as const;

  const content = (
    <Card className={cn("card-hover flex h-full flex-col", href && "group cursor-pointer")}>
      <CardContent className="flex flex-1 flex-col justify-between p-5 sm:p-5">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1 space-y-1.5">
            <p className="text-sm font-medium text-muted-foreground">{title}</p>
            <p className="text-3xl font-semibold tracking-tight">{value}</p>
            {description && (
              <p className="text-xs leading-relaxed text-muted-foreground">{description}</p>
            )}
            {trend && (
              <p className="text-xs font-medium text-emerald-600 dark:text-emerald-400">{trend}</p>
            )}
          </div>
          <div
            className={cn(
              "flex h-11 w-11 shrink-0 items-center justify-center rounded-xl",
              tones[tone],
            )}
          >
            <Icon className="h-5 w-5" />
          </div>
        </div>
        {href && (
          <div className="mt-4 flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors group-hover:text-primary">
            Open <ArrowUpRight className="h-3.5 w-3.5" />
          </div>
        )}
      </CardContent>
    </Card>
  );

  return href ? (
    <Link to={href} className="block h-full">
      {content}
    </Link>
  ) : (
    content
  );
}
