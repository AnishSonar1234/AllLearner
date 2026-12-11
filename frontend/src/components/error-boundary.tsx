import * as React from "react";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    return {
      hasError: true,
      message:
        error instanceof Error ? error.message : "An unexpected rendering error occurred.",
    };
  }

  componentDidCatch(error: unknown) {
    // Keep a console trail for local debugging without surfacing internals to users.
    console.error("AI Career Compass crashed:", error);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-background p-6">
          <div className="w-full max-w-md space-y-4 rounded-2xl border bg-card p-8 text-center shadow-soft">
            <h1 className="text-xl font-semibold">Something went wrong</h1>
            <p className="text-sm leading-relaxed text-muted-foreground">
              The app hit an unexpected error. Reloading usually fixes it. If it keeps happening,
              check the browser console and the backend logs.
            </p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex h-10 items-center justify-center rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
            >
              Reload the app
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
