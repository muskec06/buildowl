import { cn } from "../cn";

/** The owl mark (same drawing as public/icon.svg) with the product name beside it. */
export function Logo({ name, size = "md", inverted = false }: { name: string; size?: "md" | "lg"; inverted?: boolean }) {
  const ground = inverted ? "fill-brand-fg dark:fill-brand" : "fill-brand";
  const face = inverted ? "fill-brand dark:fill-brand-fg" : "fill-brand-fg";
  return (
    <span className={cn("inline-flex items-center gap-2 font-semibold", size === "lg" ? "text-2xl" : "text-base", inverted ? "text-brand-fg dark:text-fg" : "text-fg")}>
      <svg viewBox="0 0 64 64" className={size === "lg" ? "size-10" : "size-7"} aria-hidden>
        <rect width="64" height="64" rx="14" className={ground} />
        <circle cx="23" cy="28" r="8" className={face} />
        <circle cx="41" cy="28" r="8" className={face} />
        <circle cx="23" cy="28" r="3" className={ground} />
        <circle cx="41" cy="28" r="3" className={ground} />
        <path d="M28 42l4 5 4-5z" className={face} />
      </svg>
      {name}
    </span>
  );
}
