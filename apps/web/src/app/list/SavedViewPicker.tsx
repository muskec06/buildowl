import { Bookmark, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button, Input, Popover, Select } from "@/design";
import { useI18n } from "@/i18n";

import type { useSavedViews } from "./views";

const DEFAULT = "__default__";

/** Toolbar control: pick, save (as) and delete the user's saved views of a list. */
export function SavedViewPicker({ saved }: { saved: ReturnType<typeof useSavedViews> }) {
  const { t, tx } = useI18n();
  const [name, setName] = useState("");
  const [open, setOpen] = useState(false);
  const currentName = saved.views.find((v) => v.id === saved.current)?.name;
  return (
    <div className="flex items-center gap-1">
      <div className="w-48">
        <Select
          aria-label={t("list.views")}
          value={saved.current ?? DEFAULT}
          onValueChange={(v) => saved.apply(v === DEFAULT ? null : v)}
          options={[
            { value: DEFAULT, label: t("list.views.default") },
            ...saved.views.map((v) => ({ value: v.id, label: v.name })),
          ]}
        />
      </div>
      <Popover
        open={open}
        onOpenChange={(o) => {
          setOpen(o);
          if (o) setName(currentName ?? "");
        }}
        trigger={
          <Button variant="ghost" size="sm" icon={<Bookmark className="size-4" aria-hidden />}>
            {t("list.views.save")}
          </Button>
        }
      >
        <form
          className="space-y-2 p-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!name.trim()) return;
            saved.save.mutate(name.trim(), { onSuccess: () => setOpen(false) });
          }}
        >
          <Input
            aria-label={t("list.views.name")}
            placeholder={t("list.views.name")}
            value={name}
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
          />
          {saved.save.error && (
            <p role="alert" className="text-sm text-danger">
              {tx(`error.${(saved.save.error as { code?: string }).code ?? "unexpected"}`)}
            </p>
          )}
          <Button type="submit" size="sm" loading={saved.save.isPending}>
            {t("common.save")}
          </Button>
        </form>
      </Popover>
      {saved.current && (
        <Button
          variant="ghost"
          size="sm"
          aria-label={t("list.views.delete")}
          icon={<Trash2 className="size-4" aria-hidden />}
          loading={saved.remove.isPending}
          onClick={() => saved.current && saved.remove.mutate(saved.current)}
        />
      )}
    </div>
  );
}
