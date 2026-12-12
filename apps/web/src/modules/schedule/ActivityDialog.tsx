import { useQuery } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { ApiError, api, call, idempotencyKey } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { Button, DateInput, Dialog, Field, Input, Select, Table, Td, Tr, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { KINDS, linkText, useRefreshPlan, type Activity, type LinkKind, type Plan } from "./schedule";

const NONE = "__none__";
const integer = (min: number, max: number) => z.string().refine((v) => /^-?\d+$/.test(v.trim()) && Number(v) >= min && Number(v) <= max, "schedule.integer.invalid");
const weight = z.string().refine((v) => v.trim() === "" || /^\d+([.,]\d{0,6})?$/.test(v.trim()), "structure.number.invalid");

const schema = z.object({
  code: z.string().trim().min(1, "form.required").max(32, "form.too_long"),
  name: z.string().trim().min(1, "form.required").max(300, "form.too_long"),
  duration: integer(0, 5000),
  work_item_id: z.string(),
  weight,
  not_before: z.string(),
  actual_start: z.string(),
  actual_finish: z.string(),
});

const plain = (v: string | null | undefined) => (v ? (v.includes(".") ? v.replace(/0+$/, "").replace(/\.$/, "") : v) : "");

function useWorkItems(projectId: string) {
  return useQuery({
    queryKey: ["reference", "work-items", projectId],
    queryFn: () => call(api.GET("/api/v1/projects/{project_id}/work-items", { params: { path: { project_id: projectId } } })),
  });
}

/** Predecessors of an activity: list, remove, add (saved at once; the plan is recomputed). */
function Predecessors({ plan, activity, projectId }: { plan: Plan; activity: Activity; projectId: string }) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const refresh = useRefreshPlan(projectId);
  const [pred, setPred] = useState(NONE);
  const [kind, setKind] = useState<LinkKind>("FS");
  const [lag, setLag] = useState("0");
  const [busy, setBusy] = useState<string | null>(null);
  const byId = new Map(plan.activities.map((a) => [a.id, a]));
  const links = plan.dependencies.filter((d) => d.successor_id === activity.id);
  const lagOk = /^-?\d+$/.test(lag.trim()) && Math.abs(Number(lag)) <= 1000;

  async function run(id: string, action: () => Promise<unknown>) {
    setBusy(id);
    try {
      await action();
      await refresh();
    } catch (error) {
      toast({ tone: "danger", title: tx(`error.${error instanceof ApiError ? error.code : "network"}`) });
    } finally {
      setBusy(null);
    }
  }

  const add = () =>
    run("new", async () => {
      const body = { predecessor_id: pred, successor_id: activity.id, kind, lag: Number(lag) };
      await call(api.POST("/api/v1/schedule/dependencies", { body, headers: { "Idempotency-Key": idempotencyKey() } }));
      setPred(NONE);
      setLag("0");
    });

  return (
    <section aria-label={t("schedule.predecessors")} className="space-y-2 sm:col-span-2">
      <h3 className="text-sm font-semibold text-fg">{t("schedule.predecessors")}</h3>
      {links.length === 0 ? (
        <p className="text-sm text-fg-muted">{t("schedule.predecessors.none")}</p>
      ) : (
        <Table aria-label={t("schedule.predecessors")}>
          <tbody>
            {links.map((d) => {
              const p = byId.get(d.predecessor_id);
              return (
                <Tr key={d.id}>
                  <Td>{p ? `${p.code} ${p.name}` : "—"}</Td>
                  <Td>{linkText(d.kind, d.lag)}</Td>
                  <Td>
                    <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${p?.code ?? ""}`} loading={busy === d.id} icon={<Trash2 className="size-4" aria-hidden />}
                      onClick={() => void run(d.id, () => call(api.DELETE("/api/v1/schedule/dependencies/{dependency_id}", { params: { path: { dependency_id: d.id } } })))} />
                  </Td>
                </Tr>
              );
            })}
          </tbody>
        </Table>
      )}
      <div className="grid items-end gap-2 sm:grid-cols-[2fr_1fr_1fr_auto]">
        <Field label={t("schedule.field.predecessor")}>
          {(p) => (
            <Select {...p} value={pred} onValueChange={setPred}
              options={[{ value: NONE, label: "—" }, ...plan.activities.filter((a) => a.id !== activity.id).map((a) => ({ value: a.id, label: `${a.code} ${a.name}` }))]} />
          )}
        </Field>
        <Field label={t("schedule.field.kind")}>
          {(p) => <Select {...p} value={kind} onValueChange={(x) => setKind(x as LinkKind)} options={KINDS.map((k) => ({ value: k, label: t(`schedule.kind.${k}`) }))} />}
        </Field>
        <Field label={t("schedule.field.lag")} error={lagOk ? undefined : t("schedule.integer.invalid")}>
          {(p) => <Input {...p} inputMode="numeric" value={lag} onChange={(e) => setLag(e.target.value)} />}
        </Field>
        <Button variant="secondary" icon={<Plus className="size-4" aria-hidden />} disabled={pred === NONE || !lagOk} loading={busy === "new"} onClick={() => void add()}>
          {t("schedule.predecessor.add")}
        </Button>
      </div>
    </section>
  );
}

/** Add or edit an activity; predecessors are edited once the activity exists. */
export function ActivityDialog({ projectId, plan, activity, onClose }: { projectId: string; plan: Plan; activity: Activity | null; onClose: () => void }) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const refresh = useRefreshPlan(projectId);
  const items = useWorkItems(projectId);
  const [key] = useState(idempotencyKey);
  const [saving, setSaving] = useState(false);
  const form = useForm(
    schema,
    {
      code: activity?.code ?? "",
      name: activity?.name ?? "",
      duration: String(activity?.duration ?? 1),
      work_item_id: activity?.work_item_id ?? NONE,
      weight: plain(activity?.weight),
      not_before: activity?.not_before ?? "",
      actual_start: activity?.actual_start ?? "",
      actual_finish: activity?.actual_finish ?? "",
    },
    { codeFields: { duplicate_code: "code", invalid_reference: "work_item_id", schedule_actual_dates: "actual_finish" } },
  );
  const v = form.values;
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const live = activity ? (plan.activities.find((a) => a.id === activity.id) ?? activity) : null;

  async function save() {
    const values = form.validate();
    if (!values) return;
    const body = {
      code: values.code.trim(),
      name: values.name.trim(),
      duration: Number(values.duration),
      work_item_id: values.work_item_id === NONE ? null : values.work_item_id,
      weight: values.weight.trim() === "" ? null : values.weight.trim().replace(",", "."),
      not_before: values.not_before || null,
      actual_start: values.actual_start || null,
      actual_finish: values.actual_finish || null,
    };
    setSaving(true);
    try {
      const headers = { "Idempotency-Key": key };
      if (activity) await call(api.PATCH("/api/v1/schedule/activities/{activity_id}", { params: { path: { activity_id: activity.id } }, body, headers }));
      else await call(api.POST("/api/v1/schedule/activities", { body: { ...body, project_id: projectId, sort_order: plan.activities.length }, headers }));
      await refresh();
      toast({ tone: "success", title: t("schedule.saved") });
      onClose();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const date = (name: "not_before" | "actual_start" | "actual_finish", label: string, hint?: string) => (
    <Field label={label} optional={t("common.optional")} hint={hint} error={err(name)}>
      {(p) => <DateInput {...p} value={v[name]} onValueChange={(x, ok) => form.set(name, x, ok)} />}
    </Field>
  );

  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t(activity ? "schedule.activity.edit" : "schedule.activity.add")}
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
      <form noValidate className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <Field label={t("schedule.field.code")} error={err("code")}>
          {(p) => <Input {...p} maxLength={32} value={v.code} onChange={(e) => form.set("code", e.target.value)} />}
        </Field>
        <Field label={t("schedule.field.duration")} hint={t("schedule.field.duration_hint")} error={err("duration")}>
          {(p) => <Input {...p} inputMode="numeric" value={v.duration} onChange={(e) => form.set("duration", e.target.value)} />}
        </Field>
        <div className="sm:col-span-2">
          <Field label={t("schedule.field.name")} error={err("name")}>
            {(p) => <Input {...p} maxLength={300} value={v.name} onChange={(e) => form.set("name", e.target.value)} />}
          </Field>
        </div>
        <Field label={t("schedule.field.work_item")} optional={t("common.optional")} error={err("work_item_id")}>
          {(p) => (
            <Select {...p} value={v.work_item_id} onValueChange={(x) => form.set("work_item_id", x)}
              options={[{ value: NONE, label: "—" }, ...(items.data ?? []).map((w) => ({ value: w.id, label: `${w.code} ${w.name}` }))]} />
          )}
        </Field>
        <Field label={t("schedule.field.weight")} optional={t("common.optional")} error={err("weight")}>
          {(p) => <Input {...p} inputMode="decimal" value={v.weight} onChange={(e) => form.set("weight", e.target.value)} />}
        </Field>
        {date("not_before", t("schedule.field.not_before"), t("schedule.field.not_before_hint"))}
        <span aria-hidden className="hidden sm:block" />
        {date("actual_start", t("schedule.field.actual_start"))}
        {date("actual_finish", t("schedule.field.actual_finish"))}
        {form.formError && (
          <p role="alert" className="text-sm text-danger sm:col-span-2">
            {tx(form.formError)}
          </p>
        )}
      </form>
      {live ? (
        <div className="mt-4 border-t border-border pt-4">
          <Predecessors plan={plan} activity={live} projectId={projectId} />
        </div>
      ) : (
        <p className="mt-3 text-sm text-fg-muted">{t("schedule.predecessors.after_save")}</p>
      )}
    </Dialog>
  );
}
