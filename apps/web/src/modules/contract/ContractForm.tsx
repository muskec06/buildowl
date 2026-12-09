import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useCostCodes, useParties } from "@/app/reference";
import {
  Button,
  Card,
  DateInput,
  EmptyState,
  Field,
  Input,
  MoneyInput,
  Select,
  Skeleton,
  Textarea,
  compareDecimal,
  shiftDecimal,
} from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

type Contract = Schemas["ContractOut"];
type Mode = "create" | "edit" | "correct";

const MONEY = ["amount", "extra_work", "advance", "barter_amount"] as const;
const RATES = ["retention_rate", "overhead_rate", "vat_rate", "withholding_rate", "stamp_rate"] as const;
const DATES = ["contract_date", "site_handover_date", "end_date"] as const;
const NONE = "__none__";

function schema(mode: Mode) {
  const text = z.string();
  return z
    .object({
      number: mode === "correct" ? text.max(32, "form.too_long") : text.trim().min(1, "form.required").max(32, "form.too_long"),
      party_id: text.min(1, "form.required"),
      unit_id: text,
      contract_date: text,
      site_handover_date: text,
      end_date: text,
      amount: text.min(1, "form.required"),
      extra_work: text,
      advance: text,
      barter_amount: text,
      retention_rate: text,
      overhead_rate: text,
      vat_rate: text,
      withholding_rate: text,
      stamp_rate: text,
      special_terms: text.max(5000, "form.too_long"),
      reason: mode === "correct" ? text.trim().min(1, "form.required").max(2000, "form.too_long") : text,
    })
    .superRefine((v, ctx) => {
      if (v.contract_date && v.end_date && v.end_date < v.contract_date) {
        ctx.addIssue({ code: "custom", path: ["end_date"], message: "contract.form.end_before_start" });
      }
      for (const rate of RATES) {
        if (v[rate] && compareDecimal(v[rate], "100") > 0) ctx.addIssue({ code: "custom", path: [rate], message: "form.too_large" });
      }
    });
}

type Values = z.input<ReturnType<typeof schema>>;

const EMPTY: Values = {
  number: "", party_id: "", unit_id: "", contract_date: "", site_handover_date: "", end_date: "",
  amount: "", extra_work: "", advance: "", barter_amount: "",
  retention_rate: "", overhead_rate: "", vat_rate: "", withholding_rate: "", stamp_rate: "",
  special_terms: "", reason: "",
};

/** Contract -> form values (rates as percent, nulls as ""). */
function fromContract(c: Contract): Values {
  const out: Values = { ...EMPTY, number: c.number, party_id: c.party_id, unit_id: c.unit_id ?? "", special_terms: c.special_terms ?? "" };
  for (const d of DATES) out[d] = c[d] ?? "";
  for (const m of MONEY) out[m] = c[m] ?? "";
  for (const r of RATES) out[r] = c[r] == null ? "" : shiftDecimal(String(c[r]), 2);
  return out;
}

/** Form values -> API body (rates as ratios, "" as null, empty optional money as 0). */
function toBody(v: Values) {
  const body: Record<string, string | null> = {
    number: v.number.trim(),
    party_id: v.party_id,
    unit_id: v.unit_id || null,
    special_terms: v.special_terms.trim() || null,
  };
  for (const d of DATES) body[d] = v[d] || null;
  for (const m of MONEY) body[m] = v[m] || (m === "amount" ? null : "0.00");
  for (const r of RATES) body[r] = v[r] ? shiftDecimal(v[r], -2) : null;
  return body;
}

function changed(before: Record<string, string | null>, after: Record<string, string | null>) {
  const norm = (x: string | null) => (x != null && /^-?\d+(\.\d+)?$/.test(x) ? shiftDecimal(x, 0) : x);
  return Object.fromEntries(Object.entries(after).filter(([k, v]) => norm(v) !== norm(before[k] ?? null)));
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card title={title}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
    </Card>
  );
}

function FormBody({ mode, contract }: { mode: Mode; contract?: Contract }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const parties = useParties();
  const units = useCostCodes();
  const initial = contract ? { ...fromContract(contract), ...(mode === "correct" ? { number: "" } : {}) } : EMPTY;
  const readOnly = mode === "edit" && contract?.status !== "draft";
  const form = useForm(schema(mode), initial, {
    readOnly,
    codeFields: { duplicate_number: "number", contract_has_claims: "reason" },
    serverPrefix: mode === "correct" ? "changes." : "",
  });
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const back = contract ? `/contract/${contract.id}` : "/contract";

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly) return;
    const body = toBody(values);
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (mode === "create") {
        if (!current) return;
        const created = await call(
          api.POST("/api/v1/contract/contracts", {
            body: { ...body, project_id: current.id } as Schemas["ContractCreate"],
            headers,
          }),
        );
        id = created.id;
      } else if (mode === "edit") {
        const diff = changed(toBody(initial), body);
        if (Object.keys(diff).length > 0) {
          await call(
            api.PATCH("/api/v1/contract/contracts/{contract_id}", {
              params: { path: { contract_id: contract!.id } },
              body: diff as Schemas["ContractUpdate"],
              headers,
            }),
          );
        }
        id = contract!.id;
      } else {
        const diff = changed(toBody(fromContract(contract!)), body);
        if (!diff.number) delete diff.number; // server proposes <no>/R<n>
        const created = await call(
          api.POST("/api/v1/contract/contracts/{contract_id}/correct", {
            params: { path: { contract_id: contract!.id } },
            body: { reason: values.reason.trim(), changes: diff as Schemas["ContractUpdate"] },
            headers,
          }),
        );
        id = created.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["contract"] });
      await client.invalidateQueries({ queryKey: ["document-owner", "contract"] });
      navigate(`/contract/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const money = (name: (typeof MONEY)[number], optional = true) => (
    <Field label={t(`contract.field.${name}` as MessageKey)} error={err(name)} optional={optional ? t("common.optional") : undefined}>
      {(p) => <MoneyInput {...p} value={form.values[name]} disabled={form.readOnly} onValueChange={(v, ok) => form.set(name, v, ok)} />}
    </Field>
  );
  const date = (name: (typeof DATES)[number]) => (
    <Field label={t(`contract.field.${name}` as MessageKey)} error={err(name)} optional={t("common.optional")}>
      {(p) => <DateInput {...p} value={form.values[name]} disabled={form.readOnly} onValueChange={(v, ok) => form.set(name, v, ok)} />}
    </Field>
  );
  const rate = (name: (typeof RATES)[number]) => (
    <Field label={t(`contract.field.${name}` as MessageKey)} error={err(name)} optional={t("common.optional")}>
      {(p) => (
        <MoneyInput
          {...p}
          value={form.values[name]}
          places={4}
          minPlaces={0}
          currency="%"
          disabled={form.readOnly}
          onValueChange={(v, ok) => form.set(name, v, ok)}
        />
      )}
    </Field>
  );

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
      {mode === "correct" && (
        <Card title={t("contract.form.correction")}>
          <Field label={t("doc.reason")} error={err("reason")}>
            {(p) => <Textarea {...p} rows={2} value={form.values.reason} onChange={(e) => form.set("reason", e.target.value)} />}
          </Field>
        </Card>
      )}
      <Section title={t("contract.form.general")}>
        <Field
          label={t("contract.field.number")}
          error={err("number")}
          hint={mode === "correct" ? t("contract.form.revision_hint", { number: `${contract!.number.split("/R")[0]}/R…` }) : undefined}
        >
          {(p) => <Input {...p} value={form.values.number} maxLength={32} disabled={form.readOnly} onChange={(e) => form.set("number", e.target.value)} />}
        </Field>
        <Field label={t("contract.field.party")} error={err("party_id")}>
          {(p) => (
            <Select
              {...p}
              value={form.values.party_id || undefined}
              placeholder={t("contract.form.pick_party")}
              disabled={form.readOnly}
              onValueChange={(v) => form.set("party_id", v)}
              options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
            />
          )}
        </Field>
        <Field label={t("contract.field.unit")} error={err("unit_id")} optional={t("common.optional")}>
          {(p) => (
            <Select
              {...p}
              value={form.values.unit_id || NONE}
              disabled={form.readOnly}
              onValueChange={(v) => form.set("unit_id", v === NONE ? "" : v)}
              options={[{ value: NONE, label: "—" }, ...units.units.map((u) => ({ value: u.id, label: u.name }))]}
            />
          )}
        </Field>
        {date("contract_date")}
        {date("site_handover_date")}
        {date("end_date")}
      </Section>
      <Section title={t("contract.form.amounts")}>
        {money("amount", false)}
        {money("extra_work")}
        {money("advance")}
        {money("barter_amount")}
      </Section>
      <Section title={t("contract.form.rates")}>
        {RATES.map((r) => (
          <div key={r}>{rate(r)}</div>
        ))}
      </Section>
      <Card title={t("contract.field.special_terms")}>
        <Field label={t("contract.field.special_terms")} error={err("special_terms")} optional={t("common.optional")}>
          {(p) => (
            <Textarea {...p} rows={3} value={form.values.special_terms} disabled={form.readOnly} onChange={(e) => form.set("special_terms", e.target.value)} />
          )}
        </Field>
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly || (mode === "create" && !current)}>
          {t(mode === "correct" ? "contract.form.save_correction" : "common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(back)}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

/** /contract/new, /contract/:id/edit, /contract/:id/correct */
export function ContractForm({ mode }: { mode: Mode }) {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useQuery({
    queryKey: ["document-owner", "contract", id],
    queryFn: () => call(api.GET("/api/v1/contract/contracts/{contract_id}", { params: { path: { contract_id: id } } })),
    enabled: mode !== "create",
  });
  const title = t(`contract.form.title.${mode}`);
  let body: ReactNode;
  if (mode === "create") body = <FormBody mode="create" />;
  else if (detail.error) body = <EmptyState title={t("error.not_found")} />;
  else if (!detail.data) body = <Skeleton className="h-64 w-full" />;
  else body = <FormBody key={detail.data.contract.id} mode={mode} contract={detail.data.contract} />;
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <Link to={mode === "create" ? "/contract" : `/contract/${id}`} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t(mode === "create" ? "contract.list.title" : "contract.doc.contract")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">
        {title}
        {detail.data && mode !== "create" ? ` — ${detail.data.contract.number}` : ""}
      </h1>
      {body}
    </div>
  );
}
