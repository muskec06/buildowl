import { LayoutDashboard, SlidersHorizontal } from "lucide-react";
import { Suspense, useState } from "react";

import type { Me, Shell } from "@/api/hooks";
import { Button, Card, Checkbox, DateInput, EmptyState, Popover, Select, Skeleton, cn, todayIso } from "@/design";
import { useI18n } from "@/i18n";
import { MODULE_WIDGETS } from "@/modules";

import { useProject } from "../project";
import type { Basis } from "./types";

type Widget = Shell["widgets"][number];
const LAYOUT_KEY = "buildowl.dashboard";

/** Per-device overrides of the role-based default layout: key -> shown. */
function useLayout() {
  const [layout, setLayout] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(LAYOUT_KEY) ?? "{}") as Record<string, boolean>;
    } catch {
      return {};
    }
  });
  const toggle = (key: string, shown: boolean) => {
    const next = { ...layout, [key]: shown };
    localStorage.setItem(LAYOUT_KEY, JSON.stringify(next));
    setLayout(next);
  };
  return [layout, toggle] as const;
}

export function Dashboard({ me, widgets }: { me: Me; widgets: Widget[] }) {
  const { t, tx } = useI18n();
  const { current, can } = useProject();
  const [basis, setBasis] = useState<Basis>("approved");
  const [today, setToday] = useState(todayIso);
  const [layout, toggle] = useLayout();

  const available = widgets.filter((w) => MODULE_WIDGETS[w.key] && can(w.permission));
  if (!current || available.length === 0) {
    return (
      <EmptyState
        icon={<LayoutDashboard className="size-8" aria-hidden />}
        title={t("shell.welcome", { name: me.display_name })}
        body={t("shell.welcome.body")}
      />
    );
  }
  const shown = available.filter((w) => layout[w.key] ?? w.default);

  return (
    <div className="space-y-4 p-4 md:p-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-fg">{t("dashboard.title")}</h1>
          <p className="text-sm text-fg-muted">
            {current.code} · {current.name}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-48">
            <Select
              aria-label={t("dashboard.basis")}
              value={basis}
              onValueChange={(v) => setBasis(v as Basis)}
              options={(["approved", "submitted", "all"] as const).map((b) => ({
                value: b,
                label: t(`dashboard.basis.${b}`),
              }))}
            />
          </div>
          <div className="w-40">
            <DateInput
              aria-label={t("dashboard.today")}
              value={today}
              onValueChange={(v, valid) => {
                if (valid && v) setToday(v);
              }}
            />
          </div>
          <Popover
            trigger={
              <Button variant="secondary" icon={<SlidersHorizontal className="size-4" aria-hidden />}>
                {t("dashboard.layout")}
              </Button>
            }
          >
            <fieldset className="space-y-1.5 p-3">
              <legend className="pb-1 text-xs font-semibold text-fg-muted uppercase">{t("dashboard.layout")}</legend>
              {available.map((w) => (
                <Checkbox
                  key={w.key}
                  label={tx(`widget.${w.key}`)}
                  checked={layout[w.key] ?? w.default}
                  onChange={(e) => toggle(w.key, e.target.checked)}
                />
              ))}
            </fieldset>
          </Popover>
        </div>
      </header>
      {shown.length === 0 ? (
        <EmptyState title={t("dashboard.empty")} />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {shown.map((w) => {
            const Tile = MODULE_WIDGETS[w.key]!;
            return (
              <Card key={w.key} title={tx(`widget.${w.key}`)} className={cn(w.size === "full" && "lg:col-span-2")}>
                <Suspense fallback={<Skeleton className="h-40" />}>
                  <Tile projectId={current.id} basis={basis} today={today} />
                </Suspense>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
