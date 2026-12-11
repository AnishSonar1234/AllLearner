import { Compass, Home } from "lucide-react";
import { Link } from "react-router-dom";

import { BrandMark } from "@/components/brand-mark";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/providers/auth-provider";

export function NotFoundPage() {
  const { session } = useAuth();
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-background px-6 py-16">
      <div className="absolute inset-0 bg-grid-pattern" />
      <div className="absolute left-1/2 top-1/3 h-80 w-80 -translate-x-1/2 rounded-full bg-primary/10 blur-3xl" />

      <div className="relative z-10 flex w-full max-w-md flex-col items-center text-center">
        <BrandMark className="mb-10" />
        <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 text-primary">
          <Compass className="h-8 w-8" />
        </div>
        <p className="mt-6 text-sm font-semibold uppercase tracking-widest text-muted-foreground">
          404
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">
          This page is off the map
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
          The link may be outdated, or the page never existed. Let&apos;s get you back to
          something useful.
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-2">
          <Button asChild>
            <Link to={session ? "/app/dashboard" : "/"}>
              <Home className="h-4 w-4" />
              {session ? "Open dashboard" : "Back to home"}
            </Link>
          </Button>
          {!session && (
            <Button variant="outline" asChild>
              <Link to="/login">Sign in</Link>
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
