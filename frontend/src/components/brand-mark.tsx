import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

export function BrandMark({
  className,
  iconClassName,
  showName = true,
  to = "/",
}: {
  className?: string;
  iconClassName?: string;
  showName?: boolean;
  to?: string;
}) {
  return (
    <Link to={to} className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-md shadow-indigo-600/25",
          iconClassName,
        )}
      >
        <Compass className="h-5 w-5" />
      </span>
      {showName && (
        <span className="text-lg font-semibold tracking-tight text-foreground">
          AI Career <span className="text-primary">Compass</span>
        </span>
      )}
    </Link>
  );
}
