import { useEffect, useState } from "react";

/** Keeps an element rendered for `exitMs` after it closes, so it can animate out. */
export function usePresence(open: boolean, exitMs: number): boolean {
  const [present, setPresent] = useState(open);

  useEffect(() => {
    if (open) {
      setPresent(true);
      return;
    }
    const timer = setTimeout(() => setPresent(false), exitMs);
    return () => clearTimeout(timer);
  }, [open, exitMs]);

  return open || present;
}
