import { AlertTriangle, ArrowLeft, Compass } from "lucide-react";
import { Link, Navigate, Outlet, useLocation } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/providers/auth-provider";

export function ProtectedRoute() {
  const { session, loading, isConfigured } = useAuth();
  const location = useLocation();

  if (!isConfigured) {
    return <ConfigurationRequired />;
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-muted/40 p-6">
        <div className="w-full max-w-sm space-y-4">
          <Skeleton className="mx-auto h-12 w-12 rounded-xl" />
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      </div>
    );
  }

  if (!session) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return <Outlet />;
}

export function ConfigurationRequired() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/40 p-6">
      <Card className="w-full max-w-xl shadow-glow">
        <CardContent className="space-y-5 p-8">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-amber-500/10 text-amber-600">
            <AlertTriangle className="h-6 w-6" />
          </div>
          <div className="space-y-2">
            <h1 className="text-2xl font-semibold">Connect Supabase to continue</h1>
            <p className="text-sm leading-relaxed text-muted-foreground">
              Authentication is not configured yet. Add the two public Supabase variables to{" "}
              <code className="rounded bg-muted px-1.5 py-0.5 text-xs">frontend/.env.local</code>{" "}
              and restart the dev server.
            </p>
          </div>
          <pre className="overflow-x-auto rounded-lg border bg-muted/60 p-4 text-xs leading-relaxed">
{`VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key
VITE_API_BASE_URL=http://localhost:8000/api/v1`}
          </pre>
          <p className="text-sm text-muted-foreground">
            Full setup steps are in the project <strong>README.md</strong>. You can still explore
            the landing page while configuring.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link to="/">
                <ArrowLeft className="h-4 w-4" />
                Back to landing page
              </Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/login">
                <Compass className="h-4 w-4" />
                Try login
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
