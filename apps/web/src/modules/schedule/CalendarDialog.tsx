import { useState } from "react";
import { z } from "zod";

import { api, call, idempotencyKey } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { Button, Checkbox, DateInput, Dialog, Field, Textarea, dateInputText, parseDateInput, todayIso, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { useRefreshPlan, type Plan } from "./schedule";

const ISO = /^\d{4}-\d{2}-\d{2}$/;

/** Holiday lines ("01.01.2027", one per line or comma separated) → ISO dates; null if any is wrong. */
export function parseHolidays(text: string): string[] | null {
  const out: string[] = [];
  for (const part of text.split(/[\n,;]+/)) {
    const raw = part.trim();
    if (!raw) continue;
    const iso = parseDateInput(raw);
    if (!iso) return null;
    out.push(iso);
  }
  return [...new Set(out)].sort();
}

const schema = z.object({
  start_date: z.string().regex(ISO, "form.required"),
  work_saturday: z.boolean(),
  holidays: z.string().refine((v) => parseHolidays(v) !== null, "schedule.holidays.invalid"),
});

/** Project calendar: start day, Saturday work, public holidays. */
export function CalendarDialog({ projectId, plan, onClose }: { projectId: string; plan: Plan; onClose: () => void }) {
  const { t, tx, locale } = useI18n();
  const toast = useToast();
  const refresh = useRefreshPlan(projectId);
  const [key] = useState(idempotencyKey);
  const [saving, setSaving] = useState(false);
  const form = useForm(schema, {
    start_date: plan.start_date ?? todayIso(),
    work_saturday: plan.work_saturday,
    holidays: plan.holidays.map((d) => dateInputText(d, locale)).join("\n"),
  });
  const v = form.values;
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  async function save() {
    const values = form.validate();
    if (!values) return;
    setSaving(true);
    try {
      const body = { project_id: projectId, start_date: values.start_date, work_saturday: values.work_saturday, holidays: parseHolidays(values.holidays) ?? [] };
      await call(api.PUT("/api/v1/schedule/plan", { body, headers: { "Idempotency-Key": key } }));
      await refresh();
      toast({ tone: "success", title: t("schedule.saved") });
      onClose();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t("schedule.calendar")}
      description={t("schedule.calendar.intro")}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button variant="primary" loading={saving} onClick={() => void save()}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <form noValidate className="grid gap-3" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <Field label={t("schedule.field.start_date")} error={err("start_date")}>
          {(p) => <DateInput {...p} value={v.start_date} onValueChange={(x, ok) => form.set("start_date", x, ok)} />}
        </Field>
        <Checkbox label={t("schedule.field.work_saturday")} checked={v.work_saturday} onChange={(e) => form.set("work_saturday", e.target.checked)} />
        <Field label={t("schedule.field.holidays")} optional={t("common.optional")} hint={t("schedule.field.holidays_hint")} error={err("holidays")}>
          {(p) => <Textarea {...p} rows={5} value={v.holidays} onChange={(e) => form.set("holidays", e.target.value)} />}
        </Field>
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
      </form>
    </Dialog>
  );
}
