type BadgeTone = "green" | "amber" | "red" | "indigo" | "slate";

const toneClasses: Record<BadgeTone, string> = {
  green: "bg-emerald-500/15 text-emerald-400 ring-emerald-500/20",
  amber: "bg-amber-500/15 text-amber-400 ring-amber-500/20",
  red: "bg-red-500/15 text-red-400 ring-red-500/20",
  indigo: "bg-indigo-500/15 text-indigo-400 ring-indigo-500/20",
  slate: "bg-slate-700/50 text-slate-300 ring-slate-600/30",
};

export function Badge({
  children,
  tone = "slate",
}: {
  children: React.ReactNode;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${toneClasses[tone]}`}
    >
      {children}
    </span>
  );
}
