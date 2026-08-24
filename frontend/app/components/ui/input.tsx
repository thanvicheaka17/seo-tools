interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
}

export function Input({ label, className = "", id, ...props }: InputProps) {
  const inputId = id ?? label?.toLowerCase().replace(/\s+/g, "-");

  const inputEl = (
    <input
      id={inputId}
      className={`w-full rounded-md border border-border bg-surface-raised px-3 py-2 text-sm text-foreground placeholder:text-foreground-subtle transition focus:border-foreground focus:outline-none focus:ring-1 focus:ring-foreground/20 ${className}`}
      {...props}
    />
  );

  if (!label) return inputEl;

  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-foreground-subtle">
        {label}
      </span>
      {inputEl}
    </label>
  );
}
