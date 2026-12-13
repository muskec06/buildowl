import { useId, type InputHTMLAttributes, type ReactNode, type TextareaHTMLAttributes } from "react";

import { cn } from "../cn";

const CONTROL =
  "w-full rounded-md border bg-surface px-3 text-[length:var(--bo-text-size)] text-fg " +
  "placeholder:text-fg-muted disabled:bg-muted disabled:text-fg-muted " +
  "focus-visible:outline-2 focus-visible:outline-focus";

export interface FieldProps {
  label: string;
  hint?: string;
  error?: string;
  optional?: string;
  children: (props: { id: string; "aria-describedby"?: string; "aria-invalid"?: boolean }) => ReactNode;
}

/** Label + control + hint/error, wired for screen readers. */
export function Field({ label, hint, error, optional, children }: FieldProps) {
  const id = useId();
  const described = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium text-fg">
        {label}
        {optional && <span className="ml-1 font-normal text-fg-muted">({optional})</span>}
      </label>
      {children({ id, "aria-describedby": described, "aria-invalid": error ? true : undefined })}
      {error ? (
        <p id={`${id}-error`} className="text-xs text-danger" role="alert">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-hint`} className="text-xs text-fg-muted">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

export function Input({ className, ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        CONTROL,
        "h-[var(--bo-control-h)]",
        rest["aria-invalid"] ? "border-danger" : "border-border",
        rest.inputMode === "decimal" && "text-right tabular-nums",
        className,
      )}
      {...rest}
    />
  );
}

export function Textarea({ className, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(CONTROL, "min-h-20 border-border py-2", className)} {...rest} />;
}

/** Checkbox with its label (lists of toggles: columns, dashboard tiles). */
export function Checkbox({
  label,
  hideLabel,
  className,
  ...rest
}: Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & {
  label: string;
  /** Label only for screen readers (e.g. a column header already names it). */
  hideLabel?: boolean;
}) {
  return (
    <label className={cn("flex items-center gap-2 text-sm text-fg", className)}>
      <input type="checkbox" className="size-4 accent-brand" {...rest} />
      {hideLabel ? <span className="sr-only">{label}</span> : label}
    </label>
  );
}
