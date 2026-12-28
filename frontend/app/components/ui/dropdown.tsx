import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { usePresence } from "~/lib/use-presence";

const EXIT_MS = 150;

interface DropdownProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  trigger: ReactNode;
  children: ReactNode;
  align?: "left" | "right";
  className?: string;
  /** Open while the pointer is over the trigger or panel */
  openOnHover?: boolean;
}

export function Dropdown({
  open,
  onOpenChange,
  trigger,
  children,
  align = "left",
  className = "",
  openOnHover = false,
}: DropdownProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [coords, setCoords] = useState<{ top: number; left: number } | null>(null);
  const present = usePresence(open, EXIT_MS);

  function clearCloseTimer() {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
  }

  function openNow() {
    clearCloseTimer();
    onOpenChange(true);
  }

  function scheduleClose() {
    clearCloseTimer();
    closeTimer.current = setTimeout(() => onOpenChange(false), 160);
  }

  function updatePosition() {
    const triggerEl = triggerRef.current;
    if (!triggerEl) return;
    const rect = triggerEl.getBoundingClientRect();
    const panelWidth = panelRef.current?.offsetWidth ?? 256;
    let left =
      align === "right" ? rect.right - panelWidth : rect.left;
    left = Math.min(Math.max(8, left), window.innerWidth - panelWidth - 8);
    setCoords({
      top: rect.bottom + 6,
      left,
    });
  }

  useEffect(() => {
    return () => clearCloseTimer();
  }, []);

  useLayoutEffect(() => {
    if (!open) return; // keep the position while it animates out
    updatePosition();
    const frame = requestAnimationFrame(() => updatePosition());
    function onReposition() {
      updatePosition();
    }
    window.addEventListener("resize", onReposition);
    window.addEventListener("scroll", onReposition, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", onReposition);
      window.removeEventListener("scroll", onReposition, true);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, align]);

  useEffect(() => {
    if (!open) return;
    function handleClick(event: MouseEvent) {
      const target = event.target as Node;
      if (rootRef.current?.contains(target) || panelRef.current?.contains(target)) {
        return;
      }
      onOpenChange(false);
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") onOpenChange(false);
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [open, onOpenChange]);

  const panel =
    present && typeof document !== "undefined"
      ? createPortal(
          <div
            ref={panelRef}
            className={`fixed z-[300] ${open ? "" : "pointer-events-none"}`}
            style={{
              top: coords?.top ?? 0,
              left: coords?.left ?? 0,
              visibility: coords ? "visible" : "hidden",
            }}
            onMouseEnter={openOnHover ? openNow : undefined}
            onMouseLeave={openOnHover ? scheduleClose : undefined}
          >
            <div
              className={`origin-top transition duration-150 ease-out motion-reduce:transition-none starting:-translate-y-1 starting:scale-[0.98] starting:opacity-0 ${
                open ? "opacity-100" : "-translate-y-1 scale-[0.98] opacity-0"
              }`}
            >
              {children}
            </div>
          </div>,
          document.body,
        )
      : null;

  return (
    <div
      ref={rootRef}
      className={`relative shrink-0 ${className}`}
      onMouseEnter={openOnHover ? openNow : undefined}
      onMouseLeave={openOnHover ? scheduleClose : undefined}
    >
      <div
        ref={triggerRef}
        onClick={() => {
          if (openOnHover) {
            onOpenChange(true);
            return;
          }
          onOpenChange(!open);
        }}
      >
        {trigger}
      </div>
      {panel}
    </div>
  );
}

export function DropdownPanel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`min-w-[16rem] overflow-hidden rounded-lg border border-border bg-surface-raised shadow-xl ring-1 ring-black/5 dark:shadow-black/60 dark:ring-white/10 ${className}`}
    >
      {children}
    </div>
  );
}
