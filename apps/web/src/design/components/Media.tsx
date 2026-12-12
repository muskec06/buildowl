import { ImageOff } from "lucide-react";
import { useRef, type ReactNode } from "react";

import { cn } from "../cn";
import { Button, type ButtonProps } from "./Button";

export interface ImageTile {
  id: string;
  /** Thumbnail URL; without one a placeholder icon is shown. */
  src?: string | null;
  alt: string;
  /** One or two short lines under the image (date, place, tags). */
  caption?: ReactNode;
}

/** A responsive grid of square image tiles (2 columns on phones, up to 6 on wide screens). */
export function ImageGrid({
  items,
  onOpen,
  label,
}: {
  items: ImageTile[];
  onOpen?: (id: string) => void;
  label: string;
}) {
  return (
    <ul aria-label={label} className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
      {items.map((item) => (
        <li key={item.id}>
          <button
            type="button"
            onClick={() => onOpen?.(item.id)}
            className="group block w-full overflow-hidden rounded-md border border-border bg-surface text-left focus-visible:outline-2 focus-visible:outline-brand"
          >
            <div className="flex aspect-square items-center justify-center bg-muted">
              {item.src ? (
                <img src={item.src} alt={item.alt} loading="lazy" className="size-full object-cover group-hover:opacity-90" />
              ) : (
                <ImageOff className="size-6 text-fg-muted" aria-label={item.alt} />
              )}
            </div>
            {item.caption && <div className="space-y-0.5 px-2 py-1.5 text-xs text-fg-muted">{item.caption}</div>}
          </button>
        </li>
      ))}
    </ul>
  );
}

/** A full image scaled to fit its box (large view in a dialog or panel). */
export function ImageView({ src, alt }: { src: string; alt: string }) {
  return (
    <div className="flex max-h-[55vh] items-center justify-center overflow-hidden rounded-md bg-muted">
      <img src={src} alt={alt} className="max-h-[55vh] w-auto max-w-full object-contain" />
    </div>
  );
}

/**
 * A button that opens the device's file picker; `capture` asks phones for the camera.
 * The chosen files go to `onFiles` (the input is cleared so the same file can be chosen again).
 */
export function FileButton({
  onFiles,
  accept,
  multiple,
  capture,
  children,
  ...button
}: Omit<ButtonProps, "onClick" | "type"> & {
  onFiles: (files: File[]) => void;
  accept?: string;
  multiple?: boolean;
  capture?: "environment" | "user";
}) {
  const input = useRef<HTMLInputElement>(null);
  const label = typeof children === "string" ? children : button["aria-label"];
  return (
    <>
      <input
        ref={input}
        type="file"
        hidden
        accept={accept}
        multiple={multiple}
        capture={capture}
        aria-label={label}
        onChange={(e) => {
          const files = Array.from(e.target.files ?? []);
          e.target.value = "";
          if (files.length) onFiles(files);
        }}
      />
      <Button {...button} type="button" className={cn(button.className)} onClick={() => input.current?.click()}>
        {children}
      </Button>
    </>
  );
}
