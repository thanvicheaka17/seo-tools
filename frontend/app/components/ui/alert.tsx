type AlertTone = "warning" | "error" | "info";

const toneClasses: Record<AlertTone, string> = {
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-200",
  error: "border-red-500/40 bg-red-500/10 text-red-200",
  info: "border-indigo-500/40 bg-indigo-500/10 text-indigo-200",
};

export function Alert({
  children,
  tone = "warning",
}: {
  children: React.ReactNode;
  tone?: AlertTone;
}) {
  return (
    <div className={`mb-6 rounded-xl border px-4 py-3 text-sm ${toneClasses[tone]}`}>
      {children}
    </div>
  );
}
