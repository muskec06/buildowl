import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Card, DateInput, EmptyState, Field, Input, MoneyInput, Select, Skeleton, Textarea } from "@/design";
import { useI18n } from "@/i18n";

import { VAT_RATES, useCodeTree, vatLabel } from "./parts";

type Detail = Schemas["ExpenseDetailOut"];
const NONE = "__none__";

const schema = z.object({
  expense_date: z.string().min(1, "form.required"),
  cost_code_id: z.string().min(1, "form.required"),
  party_id: z.string(),
  description: z.string().trim().min(1, "form.required").max(300, "form.too_long"),
  net: z.string().min(1, "form.required").refine((v) => Number(v) > 0, "expense.net.positive"),
  vat_rate: z.string(),
  reference: z.string().max(64, "form.too_long"),
});

type Values = z.input<typeof schema>;

/** The offered rate matching a stored one ("0.200000" -> "0.20"). */
const offeredRate = (rate: string) => VAT_RATES.find((r) => Number(r) === Number(rate)) ?? "0.20";

function FormBody({ detail }: { detail?: Detail }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const parties = useParties();
  const tree = useCodeTree();
  const expense = detail?.expense;
  const form = useForm(
    schema,
    {
      expense_date: expense?.expense_date ?? "",
      cost_code_id: expense?.cost_code_id ?? "",
      party_id: expense?.party_id ?? "",
      description: expense?.description ?? "",
      net: expense?.net ?? "",
      vat_rate: expense ? offeredRate(expense.vat_rate) : "0.20",
      reference: expense?.reference ?? "",
    },
    { readOnly: Boolean(expense && expense.status !== "draft") },
  );
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly) return;
    const body = {
      expense_date: values.expense_date,
      cost_code_id: values.cost_code_id,
      party_id: values.party_id || null,
      description: values.description.trim(),
      net: values.net,
      vat_rate: values.vat_rate,
      reference: values.reference.trim() || null,
    };
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (!expense) {
        const created = await call(
          api.POST("/api/v1/cost/expenses", { body: { ...body, project_id: current?.id ?? "" } as Schemas["ExpenseCreate"], headers }),
        );
        id = created.expense.id;
      } else {
        await call(
          api.PATCH("/api/v1/cost/expenses/{expense_id}", {
            params: { path: { expense_id: expense.id } },
            body: body as Schemas["ExpenseUpdate"],
            headers,
          }),
        );
        id = expense.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["cost"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/cost/expenses/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      {form.readOnly && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">{t("form.readonly")}</p>}
      <Card title={t("request.form.general")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label={t("expense.field.expense_date")} error={err("expense_date")}>
            {(p) => <DateInput {...p} value={form.values.expense_date} disabled={form.readOnly} onValueChange={(v, ok) => form.set("expense_date", v, ok)} />}
          </Field>
          <Field label={t("request.line.cost_code")} error={err("cost_code_id")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.cost_code_id || undefined}
                disabled={form.readOnly}
                onValueChange={(v) => form.set("cost_code_id", v)}
                options={tree.map((c) => ({ value: c.id, label: `${c.code} ${c.name}` }))}
              />
            )}
          </Field>
          <Field label={t("quote.field.party")} error={err("party_id")} optional={t("common.optional")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.party_id || NONE}
                disabled={form.readOnly}
                onValueChange={(v) => form.set("party_id", v === NONE ? "" : v)}
                options={[{ value: NONE, label: "—" }, ...parties.parties.map((x) => ({ value: x.id, label: x.name }))]}
              />
            )}
          </Field>
          <Field label={t("request.field.description")} error={err("description")}>
            {(p) => <Textarea {...p} rows={1} maxLength={300} value={form.values.description} disabled={form.readOnly} onChange={(e) => form.set("description", e.target.value)} />}
          </Field>
          <Field label={t("expense.field.net")} error={err("net")}>
            {(p) => <MoneyInput {...p} value={form.values.net} disabled={form.readOnly} onValueChange={(v) => form.set("net", v)} />}
          </Field>
          <Field label={t("quote.field.vat_rate")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.vat_rate}
                disabled={form.readOnly}
                onValueChange={(v) => form.set("vat_rate", v)}
                options={VAT_RATES.map((r) => ({ value: r, label: vatLabel(r) }))}
              />
            )}
          </Field>
          <Field label={t("expense.field.reference")} error={err("reference")} optional={t("common.optional")}>
            {(p) => <Input {...p} maxLength={64} value={form.values.reference} disabled={form.readOnly} onChange={(e) => form.set("reference", e.target.value)} />}
          </Field>
        </div>
        <p className="mt-3 text-xs text-fg-muted">{t("expense.party_hint")}</p>
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly || (!expense && !current)}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(expense ? `/cost/expenses/${expense.id}` : "/cost/expenses")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("expense.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

export function useExpense(id: string) {
  return useQuery({
    queryKey: ["document-owner", "cost-expense", id],
    queryFn: () => call(api.GET("/api/v1/cost/expenses/{expense_id}", { params: { path: { expense_id: id } } })),
  });
}

/** /cost/expenses/new */
export function NewExpense() {
  const { t } = useI18n();
  return (
    <Page title={t("expense.form.title.create")} back="/cost/expenses">
      <FormBody />
    </Page>
  );
}

/** /cost/expenses/:id/edit */
export function ExpenseEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useExpense(id);
  return (
    <Page title={t("expense.form.title.edit")} back={`/cost/expenses/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.expense.id} detail={detail.data} />
      )}
    </Page>
  );
}
