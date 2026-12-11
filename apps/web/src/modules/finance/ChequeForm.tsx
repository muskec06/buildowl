import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Card, DateInput, Field, Input, MoneyInput, Select, Textarea, formatDate, formatMoney } from "@/design";
import { useI18n } from "@/i18n";

const NONE = "__none__";

const schema = z.object({
  direction: z.enum(["issued", "received"]),
  bank: z.string().trim().min(1, "form.required").max(120, "form.too_long"),
  cheque_no: z.string().trim().min(1, "form.required").max(32, "form.too_long"),
  drawer: z.string().trim().min(1, "form.required").max(300, "form.too_long"),
  party_id: z.string().min(1, "form.required"),
  due_date: z.string().min(1, "form.required"),
  amount: z.string().min(1, "form.required"),
  payment_id: z.string(),
  note: z.string().max(2000, "form.too_long"),
});

type Values = z.input<typeof schema>;

const EMPTY: Values = {
  direction: "issued", bank: "", cheque_no: "", drawer: "", party_id: "", due_date: "", amount: "", payment_id: "", note: "",
};

/** Live cheque payments of a party in the project, as select options (label: date — amount). */
export function useChequePayments(projectId: string, partyId: string) {
  const { locale } = useI18n();
  const query = useQuery({
    queryKey: ["finance", "payments", "cheque-options", projectId, partyId],
    queryFn: () => call(api.GET("/api/v1/finance/payments", { params: { query: { project_id: projectId, party_id: partyId, limit: 100 } } })),
    enabled: Boolean(projectId && partyId),
  });
  const payments = (query.data?.items ?? []).filter((p) => p.method === "cheque" && p.status !== "cancelled");
  return payments.map((p) => ({
    value: p.id,
    amount: p.amount,
    label: `${formatDate(p.payment_date, locale)} — ${p.amount === null ? "•••" : formatMoney(p.amount, locale, "₺")}`,
  }));
}

/** /finance/cheques/new */
export function NewCheque() {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const parties = useParties();
  const form = useForm(schema, EMPTY, {});
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const issued = form.values.direction === "issued";
  const payments = useChequePayments(current?.id ?? "", issued ? form.values.party_id : "");

  async function save() {
    const v = form.validate();
    if (!v || !current) return;
    const body: Schemas["ChequeCreate"] = {
      direction: v.direction,
      project_id: current.id,
      bank: v.bank.trim(),
      cheque_no: v.cheque_no.trim(),
      drawer: v.drawer.trim(),
      party_id: v.party_id,
      due_date: v.due_date,
      amount: v.amount,
      payment_id: issued && v.payment_id ? v.payment_id : null,
      note: v.note.trim() || null,
    };
    setSaving(true);
    try {
      const created = await call(api.POST("/api/v1/finance/cheques", { body, headers: { "Idempotency-Key": form.writeKey() } }));
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["finance"] });
      navigate(`/finance/cheques/${created.cheque.id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const text = (name: "bank" | "cheque_no" | "drawer", max: number) => (
    <Field label={t(`cheque.field.${name}`)} error={err(name)}>
      {(p) => <Input {...p} value={form.values[name]} maxLength={max} onChange={(e) => form.set(name, e.target.value)} />}
    </Field>
  );

  return (
    <div className="mx-auto max-w-4xl space-y-4 p-6">
      <Link to="/finance/cheques" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("cheque.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{t("cheque.form.title")}</h1>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void save();
        }}
      >
        <Card title={t("cheque.doc")}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("cheque.field.direction")} error={err("direction")}>
              {(p) => (
                <Select
                  {...p}
                  value={form.values.direction}
                  onValueChange={(v) => {
                    form.set("direction", v as Values["direction"]);
                    form.set("payment_id", "");
                  }}
                  options={(["issued", "received"] as const).map((d) => ({ value: d, label: t(`cheque.direction.${d}`) }))}
                />
              )}
            </Field>
            <Field label={t("cheque.field.party")} error={err("party_id")}>
              {(p) => (
                <Select
                  {...p}
                  value={form.values.party_id || undefined}
                  onValueChange={(v) => {
                    form.set("party_id", v);
                    form.set("payment_id", "");
                  }}
                  options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
                />
              )}
            </Field>
            {text("bank", 120)}
            {text("cheque_no", 32)}
            {text("drawer", 300)}
            <Field label={t("cheque.field.due_date")} error={err("due_date")}>
              {(p) => <DateInput {...p} value={form.values.due_date} onValueChange={(v, ok) => form.set("due_date", v, ok)} />}
            </Field>
            <Field label={t("cheque.field.amount")} error={err("amount")}>
              {(p) => <MoneyInput {...p} value={form.values.amount} onValueChange={(v, ok) => form.set("amount", v, ok)} />}
            </Field>
            {issued && (
              <Field label={t("cheque.field.payment")} error={err("payment_id")} optional={t("common.optional")} hint={t("cheque.form.payment_hint")}>
                {(p) => (
                  <Select
                    {...p}
                    value={form.values.payment_id || NONE}
                    onValueChange={(v) => {
                      const id = v === NONE ? "" : v;
                      form.set("payment_id", id);
                      const chosen = payments.find((x) => x.value === id);
                      if (chosen?.amount && !form.values.amount) form.set("amount", chosen.amount);
                    }}
                    options={[{ value: NONE, label: t("cheque.payment.none") }, ...payments.map(({ value, label }) => ({ value, label }))]}
                  />
                )}
              </Field>
            )}
            <Field label={t("cheque.field.note")} error={err("note")} optional={t("common.optional")}>
              {(p) => <Textarea {...p} rows={1} value={form.values.note} onChange={(e) => form.set("note", e.target.value)} />}
            </Field>
          </div>
        </Card>
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
        <div className="flex gap-2">
          <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={!current}>
            {t("common.save")}
          </Button>
          <Button type="button" variant="ghost" onClick={() => navigate("/finance/cheques")}>
            {t("common.cancel")}
          </Button>
        </div>
      </form>
    </div>
  );
}
