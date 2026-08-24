import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

export type ToastTone = "success" | "error" | "warning" | "info" | "default";

interface ToastItem {
  id: number;
  title: string;
  message: string;
  tone: ToastTone;
}

interface ToastContextValue {
  showToast: (message: string, tone?: ToastTone) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const TOAST_DURATION_MS = 4500;

const TONE_TITLE: Record<ToastTone, string> = {
  success: "Success",
  error: "Error",
  warning: "Warning",
  info: "Info",
  default: "Info",
};

type ResolvedTone = "success" | "error" | "warning" | "info";

function resolveTone(tone: ToastTone): ResolvedTone {
  return tone === "default" ? "info" : tone;
}

const toneStyles: Record<
  ResolvedTone,
  {
    bar: string;
    icon: string;
    panel: string;
    title: string;
    message: string;
    close: string;
  }
> = {
  success: {
    bar: "bg-green-500",
    icon: "bg-green-500",
    panel: "bg-green-50 dark:bg-neutral-800",
    title: "text-green-950 dark:text-white",
    message: "text-green-700 dark:text-neutral-400",
    close: "text-green-300 hover:text-green-500 dark:text-neutral-500 dark:hover:text-neutral-300",
  },
  error: {
    bar: "bg-red-500",
    icon: "bg-red-500",
    panel: "bg-red-50 dark:bg-neutral-800",
    title: "text-red-950 dark:text-white",
    message: "text-red-700 dark:text-neutral-400",
    close: "text-red-300 hover:text-red-500 dark:text-neutral-500 dark:hover:text-neutral-300",
  },
  warning: {
    bar: "bg-amber-500",
    icon: "bg-amber-500",
    panel: "bg-amber-50 dark:bg-neutral-800",
    title: "text-amber-950 dark:text-white",
    message: "text-amber-700 dark:text-neutral-400",
    close: "text-amber-300 hover:text-amber-500 dark:text-neutral-500 dark:hover:text-neutral-300",
  },
  info: {
    bar: "bg-foreground",
    icon: "bg-foreground",
    panel: "bg-surface-overlay dark:bg-neutral-800",
    title: "text-foreground dark:text-white",
    message: "text-foreground-muted dark:text-neutral-400",
    close: "text-foreground-subtle hover:text-foreground dark:text-neutral-500 dark:hover:text-neutral-300",
  },
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [mounted, setMounted] = useState(false);
  const nextId = useRef(0);

  useEffect(() => {
    setMounted(true);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const showToast = useCallback((message: string, tone: ToastTone = "default") => {
    const id = ++nextId.current;
    setToasts((current) => [
      ...current.slice(-2),
      { id, title: TONE_TITLE[tone], message, tone },
    ]);
  }, []);

  const viewport =
    mounted &&
    createPortal(
      <div
        aria-live="polite"
        aria-relevant="additions"
        className="pointer-events-none fixed top-4 right-4 z-[9999] flex flex-col items-end gap-3 sm:top-5 sm:right-5"
      >
        {toasts.map((toast) => (
          <ToastNotification
            key={toast.id}
            toast={toast}
            onDismiss={() => dismissToast(toast.id)}
          />
        ))}
      </div>,
      document.body,
    );

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      {viewport}
    </ToastContext.Provider>
  );
}

function ToastNotification({
  toast,
  onDismiss,
}: {
  toast: ToastItem;
  onDismiss: () => void;
}) {
  const [visible, setVisible] = useState(false);
  const tone = resolveTone(toast.tone);
  const styles = toneStyles[tone];

  useEffect(() => {
    const enterTimer = window.requestAnimationFrame(() => setVisible(true));
    const exitTimer = window.setTimeout(() => setVisible(false), TOAST_DURATION_MS - 300);
    const removeTimer = window.setTimeout(onDismiss, TOAST_DURATION_MS);

    return () => {
      window.cancelAnimationFrame(enterTimer);
      window.clearTimeout(exitTimer);
      window.clearTimeout(removeTimer);
    };
  }, [onDismiss]);

  return (
    <div
      role="status"
      className={`pointer-events-auto relative flex w-[22rem] max-w-[calc(100vw-2rem)] overflow-hidden rounded-[10px] shadow-xs transition-all duration-300 ease-out ${
        visible ? "translate-x-0 opacity-100" : "translate-x-3 opacity-0"
      }`}
    >
      <div className={`w-[5px] shrink-0 ${styles.bar}`} aria-hidden />

      <div className={`relative min-w-0 flex-1 py-4 pl-4 pr-11 ${styles.panel}`}>
        <div className="flex items-start gap-3.5">
          <span
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white shadow-sm ${styles.icon}`}
          >
            <ToastIcon tone={tone} />
          </span>

          <div className="min-w-0 flex-1 pt-0.5">
            <p className={`text-[15px] font-bold leading-tight tracking-tight ${styles.title}`}>
              {toast.title}
            </p>
            <p className={`mt-1 text-[13px] leading-relaxed ${styles.message}`}>
              {toast.message}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onDismiss}
          className={`absolute right-3 top-3 rounded p-0.5 transition ${styles.close}`}
          aria-label="Dismiss notification"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" strokeWidth="2" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
          </svg>
        </button>
      </div>
    </div>
  );
}

function ToastIcon({ tone }: { tone: ResolvedTone }) {
  const cls = "h-5 w-5";

  if (tone === "success") {
    return (
      <svg className={cls} fill="none" viewBox="0 0 24 24" strokeWidth="2.5" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
      </svg>
    );
  }
  if (tone === "error") {
    return (
      <svg className={cls} fill="none" viewBox="0 0 24 24" strokeWidth="2.5" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
      </svg>
    );
  }
  if (tone === "warning") {
    return (
      <svg className={cls} fill="none" viewBox="0 0 24 24" strokeWidth="2.5" stroke="currentColor">
        <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01" />
        <path strokeLinecap="round" strokeLinejoin="round" d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
      </svg>
    );
  }

  return (
    <svg className={cls} fill="none" viewBox="0 0 24 24" strokeWidth="2.5" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 16v-4m0-4h.01" />
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z" />
    </svg>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return ctx;
}
