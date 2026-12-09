import * as ToastPrimitive from "@radix-ui/react-toast";
import { X } from "lucide-react";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

import { useI18n } from "@/i18n";

import { cn } from "../cn";
import type { Tone } from "./Badge";

interface ToastItem {
  id: number;
  title: string;
  tone: Tone;
  action?: { label: string; onClick: () => void };
}

type Notify = (toast: Omit<ToastItem, "id">) => void;
const ToastContext = createContext<Notify | null>(null);

const BAR: Record<Tone, string> = {
  neutral: "bg-border",
  brand: "bg-brand",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
};

/** Standard success / error / undo notifications (bottom right, 5 s). */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [items, setItems] = useState<ToastItem[]>([]);
  const notify = useCallback<Notify>(
    (toast) => setItems((list) => [...list, { ...toast, id: Date.now() + list.length }]),
    [],
  );
  return (
    <ToastContext.Provider value={notify}>
      <ToastPrimitive.Provider duration={5000}>
        {children}
        {items.map((item) => (
          <ToastPrimitive.Root
            key={item.id}
            onOpenChange={(open) => !open && setItems((l) => l.filter((x) => x.id !== item.id))}
            className="flex items-center gap-3 overflow-hidden rounded-md border border-border bg-surface py-2.5 pr-2 shadow-pop"
          >
            <span className={cn("h-8 w-1 rounded-r", BAR[item.tone])} aria-hidden />
            <ToastPrimitive.Title className="flex-1 text-sm text-fg">{item.title}</ToastPrimitive.Title>
            {item.action && (
              <ToastPrimitive.Action
                altText={item.action.label}
                onClick={item.action.onClick}
                className="rounded-sm px-2 py-1 text-sm font-medium text-brand hover:bg-brand-soft"
              >
                {item.action.label}
              </ToastPrimitive.Action>
            )}
            <ToastPrimitive.Close aria-label={t("common.close")} className="p-1 text-fg-muted">
              <X className="size-4" aria-hidden />
            </ToastPrimitive.Close>
          </ToastPrimitive.Root>
        ))}
        <ToastPrimitive.Viewport className="fixed right-4 bottom-4 z-50 flex w-80 flex-col gap-2 outline-none" />
      </ToastPrimitive.Provider>
    </ToastContext.Provider>
  );
}

export function useToast(): Notify {
  const notify = useContext(ToastContext);
  if (!notify) throw new Error("useToast outside ToastProvider");
  return notify;
}
