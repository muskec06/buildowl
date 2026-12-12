import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Copy, Plus, Save, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { offlineQueue } from "@/app/offline/queue";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Card, DateInput, EmptyState, Field, Input, Select, Skeleton, Textarea, todayIso, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { NONE } from "./parts";
import { ProgressFields, type ProgressRow } from "./ProgressFields";
import { compareDecimal, decimalInput, useProgress } from "./progress";
import { WEATHER, useReport, wholeNumber, type ReportDetail } from "./reports";

const temp = z.string().refine((v) => v.trim() === "" || (wholeNumber(v) !== null && Math.abs(wholeNumber(v)!) <= 60), "report.temp.invalid");
const count = z.string().refine((v) => (wholeNumber(v) ?? 0) >= 1, "report.count.invalid");

const schema = z
  .object({
    report_date: z.string().min(1, "form.required"),
    weather: z.string(),
    temp_min: temp,
    temp_max: temp,
    work_done: z.string().max(4000, "form.too_long"),
    obstacles: z.string().max(4000, "form.too_long"),
    note: z.string().max(4000, "form.too_long"),
    crew: z.array(z.object({ trade: z.string().trim().min(1, "form.required").max(100, "form.too_long"), party_id: z.string(), headcount: count })),
    equipment: z.array(z.object({ name: z.string().trim().min(1, "form.required").max(100, "form.too_long"), quantity: count })),
    progress: z.array(
      z
        .object({ work_item_id: z.string().min(1, "form.required"), mode: z.enum(["quantity", "percent"]), value: z.string(), reason: z.string().max(300, "form.too_long") })
        .superRefine((row, ctx) => {
          const value = decimalInput(row.value, row.mode === "quantity" ? 3 : 2);
          if (value === null || (row.mode === "percent" && compareDecimal(value, "100") > 0)) {
            ctx.addIssue({ code: "custom", path: ["value"], message: row.mode === "quantity" ? "progress.quantity.invalid" : "progress.percent.invalid" });
          }
        }),
    ),
  })
  .refine((v) => {
    const lo = wholeNumber(v.temp_min);
    const hi = wholeNumber(v.temp_max);
    return lo === null || hi === null || lo <= hi;
  }, { message: "error.temp_order", path: ["temp_max"] });

type Values = z.input<typeof schema>;
type Crew = Values["crew"][number];
type Equipment = Values["equipment"][number];

const crewValues = (rows: ReportDetail["crew"]): Crew[] =>
  rows.map((c) => ({ trade: c.trade, party_id: c.party_id ?? "", headcount: String(c.headcount) }));
const equipmentValues = (rows: ReportDetail["equipment"]): Equipment[] =>
  rows.map((e) => ({ name: e.name, quantity: String(e.quantity) }));
/** "60.000" → "60", "12.50" → "12.5" (only fraction zeros). */
const trimZeros = (v: string) => (v.includes(".") ? v.replace(/0+$/, "").replace(/\.$/, "") : v);
const progressValues = (rows: ReportDetail["progress"]): ProgressRow[] =>
  rows.map((p) => ({
    work_item_id: p.work_item_id,
    mode: p.quantity !== null ? "quantity" : "percent",
    value: trimZeros(p.quantity ?? p.percent ?? "0"),
    reason: p.reason ?? "",
  }));

function FormBody({ detail }: { detail?: ReportDetail }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const { current } = useProject();
  const parties = useParties();
  const report = detail?.report;
  const progress = useProgress(report?.project_id ?? current?.id);
  const form = useForm(
    schema,
    {
      report_date: report?.report_date ?? todayIso(),
      weather: report?.weather ?? "",
      temp_min: report?.temp_min?.toString() ?? "",
      temp_max: report?.temp_max?.toString() ?? "",
      work_done: report?.work_done ?? "",
      obstacles: report?.obstacles ?? "",
      note: report?.note ?? "",
      crew: detail ? crewValues(detail.crew) : [],
      equipment: detail ? equipmentValues(detail.equipment) : [],
      progress: detail ? progressValues(detail.progress) : [],
    },
    {
      readOnly: Boolean(report && report.status !== "draft"),
      codeFields: {
        report_exists: "report_date",
        temp_order: "temp_max",
        progress_backwards: "progress",
        progress_no_plan: "progress",
        progress_parent_item: "progress",
      },
    },
  );
  const [saving, setSaving] = useState(false);
  const [copying, setCopying] = useState(false);
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const v = form.values;

  const setCrew = (i: number, patch: Partial<Crew>) => form.set("crew", v.crew.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const setEquipment = (i: number, patch: Partial<Equipment>) =>
    form.set("equipment", v.equipment.map((e, j) => (j === i ? { ...e, ...patch } : e)));

  // Approved completion before the report's day: the server's value for saved lines,
  // otherwise the project state when it was reported earlier than this day.
  const previousPercent = (workItemId: string): string | null => {
    const saved = detail?.progress.find((p) => p.work_item_id === workItemId);
    if (saved) return saved.previous_percent;
    const item = progress.data?.items.find((i) => i.work_item_id === workItemId);
    return item?.report_date && item.report_date < v.report_date ? item.completion : null;
  };

  async function copyPrevious() {
    if (!current) return;
    setCopying(true);
    try {
      const prev = await call(api.GET("/api/v1/site/reports/previous", { params: { query: { project_id: current.id, before: v.report_date } } }));
      if (!prev) {
        toast({ tone: "brand", title: t("report.copy.none") });
        return;
      }
      form.set("crew", crewValues(prev.crew));
      form.set("equipment", equipmentValues(prev.equipment));
      toast({ tone: "success", title: t("report.copy.done") });
    } catch (error) {
      form.applyError(error);
    } finally {
      setCopying(false);
    }
  }

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly) return;
    const body = {
      weather: values.weather || null,
      temp_min: wholeNumber(values.temp_min),
      temp_max: wholeNumber(values.temp_max),
      work_done: values.work_done.trim() || null,
      obstacles: values.obstacles.trim() || null,
      note: values.note.trim() || null,
      crew: values.crew.map((c) => ({ trade: c.trade.trim(), party_id: c.party_id || null, headcount: wholeNumber(c.headcount)! })),
      equipment: values.equipment.map((e) => ({ name: e.name.trim(), quantity: wholeNumber(e.quantity)! })),
      progress: values.progress.map((p) => {
        const value = decimalInput(p.value, p.mode === "quantity" ? 3 : 2)!;
        return { work_item_id: p.work_item_id, [p.mode]: value, reason: p.reason.trim() || null };
      }),
    };
    setSaving(true);
    try {
      // Through the offline queue: on site without connection the report waits on the phone.
      const result = await offlineQueue.send(
        report
          ? { method: "PATCH", path: `/api/v1/site/reports/${report.id}`, body: { kind: "json", value: body }, key: form.writeKey(), label: `${t("site.doc.daily_report")} ${values.report_date}`, invalidate: [["site", "reports"], ["document-owner"]] }
          : { method: "POST", path: "/api/v1/site/reports", body: { kind: "json", value: { ...body, project_id: current?.id, report_date: values.report_date } }, key: form.writeKey(), label: `${t("site.doc.daily_report")} ${values.report_date}`, invalidate: [["site", "reports"]] },
      );
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["site", "reports"] });
      if (result.state === "queued") {
        toast({ tone: "brand", title: t("report.queued") });
        navigate("/site/reports");
        return;
      }
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/site/reports/${(result.data as ReportDetail).report.id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const disabled = form.readOnly;
  return (
    <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); void save(); }}>
      {disabled && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">{t("form.readonly")}</p>}
      <Card title={t("report.form.day")}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="col-span-2 sm:col-span-1">
            <Field label={t("report.field.date")} error={err("report_date")}>
              {(p) => <DateInput {...p} value={v.report_date} disabled={disabled || Boolean(report)} onValueChange={(d, ok) => form.set("report_date", d, ok)} />}
            </Field>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <Field label={t("report.field.weather")} optional={t("common.optional")}>
              {(p) => (
                <Select
                  {...p}
                  value={v.weather || NONE}
                  disabled={disabled}
                  onValueChange={(w) => form.set("weather", w === NONE ? "" : w)}
                  options={[{ value: NONE, label: "—" }, ...WEATHER.map((w) => ({ value: w, label: t(`report.weather.${w}`) }))]}
                />
              )}
            </Field>
          </div>
          <Field label={t("report.field.temp_min")} error={err("temp_min")} optional={t("common.optional")}>
            {(p) => <Input {...p} inputMode="numeric" value={v.temp_min} disabled={disabled} onChange={(e) => form.set("temp_min", e.target.value)} />}
          </Field>
          <Field label={t("report.field.temp_max")} error={err("temp_max")} optional={t("common.optional")}>
            {(p) => <Input {...p} inputMode="numeric" value={v.temp_max} disabled={disabled} onChange={(e) => form.set("temp_max", e.target.value)} />}
          </Field>
        </div>
      </Card>

      <Card
        title={t("report.form.crew")}
        actions={
          !report && !disabled ? (
            <Button type="button" size="sm" variant="ghost" loading={copying} icon={<Copy className="size-4" aria-hidden />} onClick={() => void copyPrevious()}>
              {t("report.copy")}
            </Button>
          ) : undefined
        }
      >
        <div className="space-y-3">
          {v.crew.map((c, i) => (
            <div key={i} className="grid grid-cols-[1fr_5rem_auto] items-end gap-2 sm:grid-cols-[2fr_2fr_6rem_auto]">
              <Field label={t("report.field.trade")} error={err(`crew.${i}.trade`)}>
                {(p) => <Input {...p} maxLength={100} value={c.trade} disabled={disabled} onChange={(e) => setCrew(i, { trade: e.target.value })} />}
              </Field>
              <div className="order-last col-span-3 sm:order-none sm:col-span-1">
                <Field label={t("report.field.party")} optional={t("common.optional")}>
                  {(p) => (
                    <Select
                      {...p}
                      value={c.party_id || NONE}
                      disabled={disabled}
                      onValueChange={(x) => setCrew(i, { party_id: x === NONE ? "" : x })}
                      options={[{ value: NONE, label: "—" }, ...parties.parties.map((x) => ({ value: x.id, label: x.name }))]}
                    />
                  )}
                </Field>
              </div>
              <Field label={t("report.field.people")} error={err(`crew.${i}.headcount`)}>
                {(p) => <Input {...p} inputMode="numeric" value={c.headcount} disabled={disabled} onChange={(e) => setCrew(i, { headcount: e.target.value })} />}
              </Field>
              {!disabled && (
                <Button type="button" variant="ghost" aria-label={`${t("common.delete")} — ${c.trade || i + 1}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => form.set("crew", v.crew.filter((_, j) => j !== i))} />
              )}
            </div>
          ))}
          {!disabled && (
            <Button type="button" size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => form.set("crew", [...v.crew, { trade: "", party_id: "", headcount: "1" }])}>
              {t("report.crew.add")}
            </Button>
          )}
        </div>
      </Card>

      <Card title={t("report.form.equipment")}>
        <div className="space-y-3">
          {v.equipment.map((e, i) => (
            <div key={i} className="grid grid-cols-[1fr_5rem_auto] items-end gap-2">
              <Field label={t("report.field.machine")} error={err(`equipment.${i}.name`)}>
                {(p) => <Input {...p} maxLength={100} value={e.name} disabled={disabled} onChange={(x) => setEquipment(i, { name: x.target.value })} />}
              </Field>
              <Field label={t("report.field.quantity")} error={err(`equipment.${i}.quantity`)}>
                {(p) => <Input {...p} inputMode="numeric" value={e.quantity} disabled={disabled} onChange={(x) => setEquipment(i, { quantity: x.target.value })} />}
              </Field>
              {!disabled && (
                <Button type="button" variant="ghost" aria-label={`${t("common.delete")} — ${e.name || i + 1}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => form.set("equipment", v.equipment.filter((_, j) => j !== i))} />
              )}
            </div>
          ))}
          {!disabled && (
            <Button type="button" size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => form.set("equipment", [...v.equipment, { name: "", quantity: "1" }])}>
              {t("report.equipment.add")}
            </Button>
          )}
        </div>
      </Card>

      <ProgressFields
        rows={v.progress}
        onChange={(rows) => form.set("progress", rows)}
        items={progress.data?.items ?? []}
        previous={previousPercent}
        disabled={disabled}
        error={err}
        formError={err("progress")}
      />

      <Card title={t("report.form.work")}>
        <div className="grid gap-3">
          <Field label={t("report.field.work_done")} error={err("work_done")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={4} maxLength={4000} value={v.work_done} disabled={disabled} onChange={(e) => form.set("work_done", e.target.value)} />}
          </Field>
          <Field label={t("report.field.obstacles")} error={err("obstacles")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={2} maxLength={4000} value={v.obstacles} disabled={disabled} onChange={(e) => form.set("obstacles", e.target.value)} />}
          </Field>
          <Field label={t("site.field.note")} error={err("note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={2} maxLength={4000} value={v.note} disabled={disabled} onChange={(e) => form.set("note", e.target.value)} />}
          </Field>
        </div>
      </Card>

      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={disabled || (!report && !current)}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(report ? `/site/reports/${report.id}` : "/site/reports")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("report.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

/** /site/reports/new */
export function NewReport() {
  const { t } = useI18n();
  return (
    <Page title={t("report.form.title.create")} back="/site/reports">
      <FormBody />
    </Page>
  );
}

/** /site/reports/:id/edit */
export function ReportEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useReport(id);
  return (
    <Page title={t("report.form.title.edit")} back={`/site/reports/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.report.id} detail={detail.data} />
      )}
    </Page>
  );
}

