import { useToast, type ToastTone } from "./toast";
import { Button } from "./ui/button";

const SAMPLES: { tone: ToastTone; message: string }[] = [
  { tone: "success", message: "Your changes were saved successfully." },
  { tone: "error", message: "Something went wrong. Please try again." },
  { tone: "warning", message: "This action may affect existing data." },
  { tone: "info", message: "New features are available in settings." },
];

export function NotificationPreview() {
  const { showToast } = useToast();

  return (
    <section className="mb-8 rounded-lg border border-dashed border-border bg-surface-raised/60 p-4 dark:bg-surface-overlay/40">
      <div className="mb-3">
        <h2 className="text-sm font-semibold text-foreground">Notification preview</h2>
        <p className="mt-0.5 text-xs text-foreground-muted">
          Click a button to test each toast style (top right).
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {SAMPLES.map(({ tone, message }) => (
          <Button
            key={tone}
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => showToast(message, tone)}
          >
            {tone.charAt(0).toUpperCase() + tone.slice(1)}
          </Button>
        ))}
        <Button
          type="button"
          size="sm"
          variant="ghost"
          onClick={() => {
            SAMPLES.forEach(({ tone, message }, index) => {
              window.setTimeout(() => showToast(message, tone), index * 400);
            });
          }}
        >
          Show all
        </Button>
      </div>
    </section>
  );
}
