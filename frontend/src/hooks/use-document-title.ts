import * as React from "react";

/**
 * Sets the browser tab title for a page and restores the previous title on
 * unmount. Small polish detail that makes the app feel finished.
 */
export function useDocumentTitle(title: string) {
  React.useEffect(() => {
    const previous = document.title;
    document.title = `${title} · AI Career Compass`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}
