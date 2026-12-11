import { AlertTriangle, RefreshCw } from "lucide-react";
import { Outlet } from "react-router-dom";

import { Header } from "@/components/layout/header";
import { Sidebar } from "@/components/layout/sidebar";
import { Button } from "@/components/ui/button";
import { ProfileProvider, useProfile } from "@/providers/profile-provider";

function ProfileWarning() {
  const { error, refresh } = useProfile();
  if (!error) return null;
  return (
    <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-800 dark:text-amber-200 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center gap-2">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        <span className="min-w-0 flex-1">{error}</span>
        <Button
          size="sm"
          variant="outline"
          className="h-7 border-amber-500/40 bg-transparent text-amber-900 hover:bg-amber-500/10 dark:text-amber-100"
          onClick={() => void refresh()}
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </Button>
      </div>
    </div>
  );
}

function AppShellLayout() {
  return (
    <div className="min-h-screen bg-muted/30">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 border-r lg:block">
        <Sidebar />
      </aside>

      <div className="lg:pl-64">
        <Header />
        <ProfileWarning />
        <main
          id="main-content"
          className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function AppShell() {
  return (
    <ProfileProvider>
      <AppShellLayout />
    </ProfileProvider>
  );
}
