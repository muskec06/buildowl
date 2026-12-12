import { Plus, Trash2, TriangleAlert } from "lucide-react";

import { Button, Card, Field, Input, PercentText, Select } from "@/design";
import { useI18n } from "@/i18n";

import { NONE } from "./parts";
import { compareDecimal, decimalInput, percentRatio, quantityPercent, type ProgressItem } from "./progress";

export type ProgressRow = { work_item_id: string; mode: "quantity" | "percent"; value: string; reason: string };

/** Completion % of a typed row, or null while the value is not a valid number. */
export function rowPercent(row: ProgressRow, item: ProgressItem | undefined): string | null {
  const value = decimalInput(row.value, row.mode === "quantity" ? 3 : 2);
  if (value === null) return null;
  if (row.mode === "percent") return compareDecimal(value, "100") > 0 ? null : value;
  return item?.planned_quantity ? quantityPercent(value, item.planned_quantity) : null;
}

/**
 * Progress lines of a daily report: a leaf work item's cumulative state on that day, as the
 * quantity done so far (items with a planned quantity) or a percentage. A state below the
 * previous approved one shows a warning and asks for a reason.
 */
export function ProgressFields({
  rows,
  onChange,
  items,
  previous,
  disabled,
  error,
  formError,
}: {
  rows: ProgressRow[];
  onChange: (rows: ProgressRow[]) => void;
  items: ProgressItem[];
  /** Approved completion % before the report's day, per work item. */
  previous: (workItemId: string) => string | null;
  disabled: boolean;
  error: (name: string) => string | undefined;
  formError?: string;
}) {
  const { t } = useI18n();
  const byId = new Map(items.map((i) => [i.work_item_id, i]));
  const set = (i: number, patch: Partial<ProgressRow>) => onChange(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const used = new Set(rows.map((r) => r.work_item_id));

  return (
    <Card title={t("progress.title")}>
      <div className="space-y-4">
        {items.length === 0 && <p className="text-sm text-fg-muted">{t("progress.no_items")}</p>}
        {rows.map((row, i) => {
          const item = byId.get(row.work_item_id);
          const pct = rowPercent(row, item);
          const prev = row.work_item_id ? previous(row.work_item_id) : null;
          const backwards = pct !== null && prev !== null && compareDecimal(pct, prev) < 0;
          const label = item ? `${item.code} ${item.name}` : String(i + 1);
          return (
            <div key={i} className="space-y-2 rounded-md border border-border p-3" data-progress-row={i}>
              <div className="grid grid-cols-[1fr_auto] items-end gap-2">
                <Field label={t("progress.field.item")} error={error(`progress.${i}.work_item_id`)}>
                  {(p) => (
                    <Select
                      {...p}
                      value={row.work_item_id || NONE}
                      disabled={disabled}
                      onValueChange={(x) => {
                        const next = byId.get(x);
                        set(i, { work_item_id: x === NONE ? "" : x, mode: next?.planned_quantity ? "quantity" : "percent" });
                      }}
                      options={[
                        { value: NONE, label: "—" },
                        ...items
                          .filter((x) => x.work_item_id === row.work_item_id || !used.has(x.work_item_id))
                          .map((x) => ({ value: x.work_item_id, label: `${x.code} ${x.name}` })),
                      ]}
                    />
                  )}
                </Field>
                {!disabled && (
                  <Button type="button" variant="ghost" aria-label={`${t("common.delete")} — ${label}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => onChange(rows.filter((_, j) => j !== i))} />
                )}
              </div>
              <div className="grid grid-cols-2 items-end gap-2 sm:grid-cols-[10rem_1fr_auto]">
                <Field label={t("progress.field.mode")}>
                  {(p) => (
                    <Select
                      {...p}
                      value={row.mode}
                      disabled={disabled || !item?.planned_quantity}
                      onValueChange={(m) => set(i, { mode: m as ProgressRow["mode"] })}
                      options={[
                        ...(item?.planned_quantity ? [{ value: "quantity", label: `${t("progress.mode.quantity")}${item.unit ? ` (${item.unit})` : ""}` }] : []),
                        { value: "percent", label: t("progress.mode.percent") },
                      ]}
                    />
                  )}
                </Field>
                <Field label={t(row.mode === "quantity" ? "progress.field.quantity" : "progress.field.percent")} error={error(`progress.${i}.value`)}>
                  {(p) => <Input {...p} inputMode="decimal" value={row.value} disabled={disabled} onChange={(e) => set(i, { value: e.target.value })} />}
                </Field>
                <p className="col-span-2 text-sm text-fg-muted sm:col-span-1 sm:pb-2" aria-live="polite">
                  {pct !== null && (
                    <>
                      {t("progress.completion")}: <PercentText value={percentRatio(pct)} />
                    </>
                  )}
                  {prev !== null && (
                    <>
                      {" · "}
                      {t("progress.previous")}: <PercentText value={percentRatio(prev)} />
                    </>
                  )}
                </p>
              </div>
              {(backwards || row.reason) && (
                <div className="space-y-1">
                  {backwards && (
                    <p className="flex items-center gap-1 text-sm text-warning">
                      <TriangleAlert className="size-4" aria-hidden />
                      {t("progress.backwards")}
                    </p>
                  )}
                  <Field label={t("progress.field.reason")} error={error(`progress.${i}.reason`)}>
                    {(p) => <Input {...p} maxLength={300} value={row.reason} disabled={disabled} onChange={(e) => set(i, { reason: e.target.value })} />}
                  </Field>
                </div>
              )}
            </div>
          );
        })}
        {formError && (
          <p role="alert" className="text-sm text-danger">
            {formError}
          </p>
        )}
        {!disabled && items.length > 0 && (
          <Button
            type="button"
            size="sm"
            variant="secondary"
            icon={<Plus className="size-4" aria-hidden />}
            onClick={() => onChange([...rows, { work_item_id: "", mode: "percent", value: "", reason: "" }])}
          >
            {t("progress.add")}
          </Button>
        )}
      </div>
    </Card>
  );
}
