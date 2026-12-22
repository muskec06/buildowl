import { Search } from "lucide-react";
import { useEffect, useMemo, useState, type KeyboardEvent } from "react";

import { Dialog, cn } from "@/design";
import { useI18n } from "@/i18n";

export interface Command {
  id: string;
  label: string;
  run: () => void;
}

/** Ctrl+K / ⌘K: filter menu entries and actions by typing; arrows + Enter to run. */
export function CommandPalette({ commands }: { commands: Command[] }) {
  const { t, locale } = useI18n();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);

  useEffect(() => {
    function onKey(event: globalThis.KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((o) => !o);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const matches = useMemo(() => {
    const needle = text.trim().toLocaleLowerCase(locale);
    return commands.filter((c) => c.label.toLocaleLowerCase(locale).includes(needle));
  }, [commands, text, locale]);

  function close() {
    setOpen(false);
    setText("");
    setActive(0);
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") setActive((i) => Math.min(i + 1, matches.length - 1));
    else if (event.key === "ArrowUp") setActive((i) => Math.max(i - 1, 0));
    else if (event.key === "Enter" && matches[active]) {
      matches[active].run();
      close();
    } else return;
    event.preventDefault();
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="flex h-9 w-full min-w-0 max-w-md items-center gap-2 rounded-md border border-border bg-surface px-3 text-sm text-fg-muted hover:bg-muted"
      >
        <Search className="size-4" aria-hidden />
        <span className="min-w-0 flex-1 truncate text-left">{t("shell.search")}</span>
        <kbd className="hidden rounded-sm border border-border px-1.5 sm:inline font-mono text-[11px]">{t("shell.search.hint")}</kbd>
      </button>
      <Dialog open={open} onOpenChange={(o) => (o ? setOpen(true) : close())} title={t("shell.search")}>
        <input
          autoFocus
          role="combobox"
          aria-expanded
          aria-controls="command-list"
          aria-label={t("shell.search")}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          className="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-fg"
        />
        <ul id="command-list" role="listbox" className="mt-2 max-h-72 overflow-y-auto">
          {matches.length === 0 && <li className="px-3 py-2 text-sm text-fg-muted">{t("shell.search.empty")}</li>}
          {matches.map((c, i) => (
            <li
              key={c.id}
              role="option"
              aria-selected={i === active}
              onMouseEnter={() => setActive(i)}
              onClick={() => {
                c.run();
                close();
              }}
              className={cn("cursor-pointer rounded-md px-3 py-2 text-sm text-fg", i === active && "bg-muted")}
            >
              {c.label}
            </li>
          ))}
        </ul>
      </Dialog>
    </>
  );
}
