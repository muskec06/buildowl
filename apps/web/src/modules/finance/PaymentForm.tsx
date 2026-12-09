import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { changedFields } from "@/app/form/diff";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import {
  Button,
  Card,
  DateInput,
  EmptyState,
  Field,
  Input,
  MoneyInput,
  MoneyText,
  Select,
  Skeleton,
  Table,
  Td,
  Textarea,
  Th,
  Tr,
  compareDecimal,
  sumMoney,
} from "@/design";
import { useI18n } from "@/i18n";

import { negate, targetLabel } from "./parts";

type Payment = Schemas["PaymentOut"];
type Allocation = Schemas["AllocationOut"];
type Method = Schemas["PaymentMethod"];
type Kind = Allocation["kind"];

const METHODS: Method[] = ["transfer", "cash", "cheque"];

const schema = z.object({
  party_id: z.string().min(1, "form.required"),
  payment_date: z.string().min(1, "form.required"),
  amount: z.string().min(1, "form.required"),
  method: z.string().min(1, "form.required"),
  reference: z.string().max(64, "form.too_long"),
  description: z.string().max(2000, "form.too_long"),
});

type Values = z.input<typeof schema>;

const EMPTY: Values = { party_id: "", payment_date: "", amount: "", method: "transfer", reference: "", description: "" };

function fromPayment(p: Payment): Values {
  return {
    party_id: p.party_id,
    payment_date: p.payment_date,
    amount: p.amount ?? "",
    method: p.method,
    reference: p.reference ?? "",
    description: p.description ?? "",
  };
}

function toBody(v: Values) {
  return {
    party_id: v.party_id || null,
    payment_date: v.payment_date || null,
    amount: v.amount || null,
    method: v.method || null,
    reference: v.reference.trim() || null,
    description: v.description.trim() || null,
  };
}

/** Allocation amounts keyed by "kind:target_id". */
type Amounts = Record<string, string>;

const keyOf = (kind: Kind, id: string) => `${kind}:${id}`;

function fromAllocations(list: readonly Allocation[]): Amounts {
  return Object.fromEntries(list.map((a) => [keyOf(a.kind, a.target_id), a.amount ?? ""]));
}

/** Non-zero amounts as API allocations, in a stable order. */
function toAllocations(amounts: Amounts): Schemas["AllocationIn"][] {
  return Object.entries(amounts)
    .filter(([, v]) => v !== "" && compareDecimal(v, "0") !== 0)
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([k, amount]) => {
      const [kind, target_id] = k.split(":") as [Kind, string];
      return { kind, target_id, amount };
    });
}

function FormBody({ payment, allocations }: { payment?: Payment; allocations?: readonly Allocation[] }) {
  const { t, tx, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const parties = useParties();
  const projectId = payment?.project_id ?? current?.id ?? "";
  const initial = payment ? fromPayment(payment) : EMPTY;
  const initialAmounts = fromAllocations(allocations ?? []);
  const readOnly = Boolean(payment && payment.status !== "draft");
  const form = useForm(schema, initial, { readOnly });
  const [amounts, setAmounts] = useState<Amounts>(initialAmounts);
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  const partyId = form.values.party_id;
  const targets = useQuery({
    queryKey: ["finance", "targets", projectId, partyId, payment?.id ?? null],
    queryFn: () =>
      call(
        api.GET("/api/v1/finance/targets", {
          params: { query: { project_id: projectId, party_id: partyId, ...(payment ? { payment_id: payment.id } : {}) } },
        }),
      ),
    enabled: Boolean(projectId && partyId),
  });

  const allocated = sumMoney(Object.values(amounts));
  const amount = form.values.amount || "0";
  const unallocated = sumMoney([amount, negate(allocated)]);
  const over = compareDecimal(unallocated, "0") < 0;

  function setAmount(key: string, value: string) {
    setAmounts((prev) => ({ ...prev, [key]: value }));
  }

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly || over) return;
    const body = toBody(values);
    const allocs = toAllocations(amounts);
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (!payment) {
        const created = await call(
          api.POST("/api/v1/finance/payments", {
            body: { ...body, project_id: projectId, allocations: allocs } as Schemas["PaymentCreate"],
            headers,
          }),
        );
        id = created.payment.id;
      } else {
        const diff: Record<string, unknown> = changedFields(toBody(initial), body);
        if (JSON.stringify(allocs) !== JSON.stringify(toAllocations(initialAmounts))) diff.allocations = allocs;
        if (Object.keys(diff).length > 0) {
          await call(
            api.PATCH("/api/v1/finance/payments/{payment_id}", {
              params: { path: { payment_id: payment.id } },
              body: diff as Schemas["PaymentUpdate"],
              headers,
            }),
          );
        }
        id = payment.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["finance"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/finance/payments/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const rows = targets.data ?? [];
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
      <Card title={t("payment.form.general")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label={t("payment.field.party")} error={err("party_id")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.party_id || undefined}
                disabled={form.readOnly}
                onValueChange={(v) => {
                  form.set("party_id", v);
                  setAmounts({});
                }}
                options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
              />
            )}
          </Field>
          <Field label={t("payment.field.payment_date")} error={err("payment_date")}>
            {(p) => <DateInput {...p} value={form.values.payment_date} disabled={form.readOnly} onValueChange={(v, ok) => form.set("payment_date", v, ok)} />}
          </Field>
          <Field label={t("payment.field.amount")} error={err("amount")}>
            {(p) => <MoneyInput {...p} value={form.values.amount} disabled={form.readOnly} onValueChange={(v, ok) => form.set("amount", v, ok)} />}
          </Field>
          <Field label={t("payment.field.method")} error={err("method")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.method || undefined}
                disabled={form.readOnly}
                onValueChange={(v) => form.set("method", v)}
                options={METHODS.map((m) => ({ value: m, label: t(`payment.method.${m}`) }))}
              />
            )}
          </Field>
          <Field label={t("payment.field.reference")} error={err("reference")} optional={t("common.optional")}>
            {(p) => <Input {...p} value={form.values.reference} maxLength={64} disabled={form.readOnly} onChange={(e) => form.set("reference", e.target.value)} />}
          </Field>
          <Field label={t("payment.field.description")} error={err("description")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={1} value={form.values.description} disabled={form.readOnly} onChange={(e) => form.set("description", e.target.value)} />}
          </Field>
        </div>
      </Card>
      <Card title={t("payment.form.allocations")}>
        {!partyId ? (
          <p className="text-sm text-fg-muted">{t("payment.alloc.choose_party")}</p>
        ) : targets.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : rows.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("payment.alloc.none")}</p>
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>{t("payment.alloc.target")}</Th>
                <Th numeric>{t("payment.alloc.due")}</Th>
                <Th numeric>{t("payment.alloc.others")}</Th>
                <Th numeric>{t("payment.alloc.open")}</Th>
                <Th numeric>{t("payment.alloc.amount")}</Th>
                <Th>
                  <span className="sr-only">{t("payment.alloc.fill")}</span>
                </Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const key = keyOf(r.kind, r.target_id);
                const label = targetLabel(t, locale, r);
                const open = r.open ?? "0.00";
                return (
                  <Tr key={key}>
                    <Td>{label}</Td>
                    <Td numeric>
                      <MoneyText value={r.due} />
                    </Td>
                    <Td numeric>
                      <MoneyText value={r.allocated} />
                    </Td>
                    <Td numeric>
                      <MoneyText value={open} />
                    </Td>
                    <Td numeric>
                      <MoneyInput
                        aria-label={`${t("payment.alloc.amount")} — ${label}`}
                        value={amounts[key] ?? ""}
                        disabled={form.readOnly}
                        onValueChange={(v) => setAmount(key, v)}
                      />
                    </Td>
                    <Td>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={form.readOnly || compareDecimal(open, "0") <= 0}
                        onClick={() => {
                          const rest = sumMoney([unallocated, amounts[key] ?? "0"]);
                          const fill = compareDecimal(rest, open) < 0 ? rest : open;
                          setAmount(key, compareDecimal(fill, "0") > 0 ? fill : "");
                        }}
                      >
                        {t("payment.alloc.fill")}
                      </Button>
                    </Td>
                  </Tr>
                );
              })}
            </tbody>
          </Table>
        )}
        <dl className="mt-3 flex gap-6 text-sm">
          <div>
            <dt className="text-xs text-fg-muted">{t("payment.field.allocated")}</dt>
            <dd className="font-semibold text-fg">
              <MoneyText value={allocated} />
            </dd>
          </div>
          <div>
            <dt className="text-xs text-fg-muted">{t("payment.field.unallocated")}</dt>
            <dd className="font-semibold text-fg">
              <MoneyText value={unallocated} />
            </dd>
          </div>
        </dl>
        {over && (
          <p role="alert" className="mt-2 text-sm text-danger">
            {t("payment.alloc.over")}
          </p>
        )}
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly || over}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(payment ? `/finance/payments/${payment.id}` : "/finance")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-6xl space-y-4 p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("payment.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

/** /finance/payments/new */
export function NewPayment() {
  const { t } = useI18n();
  return (
    <Page title={t("payment.form.title.create")} back="/finance">
      <FormBody />
    </Page>
  );
}

/** /finance/payments/:id/edit */
export function PaymentEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useQuery({
    queryKey: ["document-owner", "payment", id],
    queryFn: () => call(api.GET("/api/v1/finance/payments/{payment_id}", { params: { path: { payment_id: id } } })),
  });
  const data = detail.data;
  return (
    <Page title={t("payment.form.title.edit")} back={`/finance/payments/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={data.payment.id} payment={data.payment} allocations={data.allocations} />
      )}
    </Page>
  );
}
