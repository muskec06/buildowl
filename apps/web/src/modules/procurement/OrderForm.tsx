import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, Save, Trash2 } from "lucide-react";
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
  Table,
  Td,
  Textarea,
  Th,
  Tr,
} from "@/design";
import { useI18n } from "@/i18n";

import { useOrder } from "./OrderDetail";
import { VAT_RATES, vatLabel } from "./parts";

type Detail = Schemas["OrderDetailOut"];

const schema = z.object({
  party_id: z.string().min(1, "form.required"),
  order_date: z.string().min(1, "form.required"),
  delivery_due: z.string(),
  note: z.string().max(2000, "form.too_long"),
});

type Values = z.input<typeof schema>;

type Line = {
  key: number;
  id?: string;
  description: string;
  quantity: string;
  unit: string;
  unit_price: string;
  vat_rate: string;
  cost_code_id: string;
};

let nextKey = 1;
const blankLine = (): Line => ({
  key: nextKey++,
  description: "",
  quantity: "",
  unit: "",
  unit_price: "",
  vat_rate: "0.20",
  cost_code_id: "",
});
const lineComplete = (l: Line) =>
  Boolean(l.description.trim() && l.quantity && l.unit.trim() && l.unit_price && l.cost_code_id);

/** Direct order (lines entered here) or a draft's edit; an order made from a quote only
 * changes its quantities (prices come from the quote). */
function FormBody({ detail }: { detail?: Detail }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const parties = useParties();
  const costCodes = useCostCodes();
  const order = detail?.order;
  const fromQuote = Boolean(order?.quote_id);
  const readOnly = Boolean(order && order.status !== "draft");
  const form = useForm(
    schema,
    {
      party_id: order?.party_id ?? "",
      order_date: order?.order_date ?? "",
      delivery_due: order?.delivery_due ?? "",
      note: order?.note ?? "",
    },
    { readOnly },
  );
  const [lines, setLines] = useState<Line[]>(() =>
    detail
      ? detail.lines.map((l) => ({
          key: nextKey++,
          id: l.id,
          description: l.description,
          quantity: l.quantity,
          unit: l.unit,
          unit_price: l.unit_price ?? "",
          vat_rate: l.vat_rate,
          cost_code_id: l.cost_code_id,
        }))
      : [blankLine()],
  );
  const [lineError, setLineError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const setLine = (key: number, patch: Partial<Line>) =>
    setLines((prev) => prev.map((l) => (l.key === key ? { ...l, ...patch } : l)));

  async function save() {
    const values = form.validate();
    const used = fromQuote ? lines : lines.filter((l) => l.description || l.quantity || l.unit || l.unit_price || l.cost_code_id);
    const linesOk = used.length > 0 && (fromQuote ? used.every((l) => l.quantity) : used.every(lineComplete));
    setLineError(linesOk ? null : "order.lines.incomplete");
    if (!values || !linesOk || form.readOnly) return;
    const header = {
      order_date: values.order_date,
      delivery_due: values.delivery_due || null,
      note: values.note.trim() || null,
    };
    const fullLines = used.map((l) => ({
      description: l.description.trim(),
      quantity: l.quantity,
      unit: l.unit.trim(),
      unit_price: l.unit_price,
      vat_rate: l.vat_rate,
      cost_code_id: l.cost_code_id,
    }));
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (!order) {
        const created = await call(
          api.POST("/api/v1/procurement/orders", {
            body: { ...header, project_id: current?.id ?? "", party_id: values.party_id, lines: fullLines } as Schemas["OrderCreate"],
            headers,
          }),
        );
        id = created.order.id;
      } else {
        const body = fromQuote
          ? { ...header, quantities: used.map((l) => ({ id: l.id!, quantity: l.quantity })) }
          : { ...header, lines: fullLines };
        await call(
          api.PATCH("/api/v1/procurement/orders/{order_id}", {
            params: { path: { order_id: order.id } },
            body: body as Schemas["OrderUpdate"],
            headers,
          }),
        );
        id = order.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["procurement"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/procurement/orders/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const fixed = form.readOnly || fromQuote;
  const codeOptions = costCodes.codes.map((c) => ({ value: c.id, label: `${c.code} ${c.name}` }));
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
      {fromQuote && !form.readOnly && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">{t("order.from_quote_hint")}</p>}
      <Card title={t("request.form.general")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label={t("quote.field.party")} error={err("party_id")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.party_id || undefined}
                disabled={Boolean(order) || form.readOnly}
                onValueChange={(v) => form.set("party_id", v)}
                options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
              />
            )}
          </Field>
          <Field label={t("order.field.order_date")} error={err("order_date")}>
            {(p) => <DateInput {...p} value={form.values.order_date} disabled={form.readOnly} onValueChange={(v, ok) => form.set("order_date", v, ok)} />}
          </Field>
          <Field label={t("order.field.delivery_due")} error={err("delivery_due")} optional={t("common.optional")}>
            {(p) => <DateInput {...p} value={form.values.delivery_due} disabled={form.readOnly} onValueChange={(v, ok) => form.set("delivery_due", v, ok)} />}
          </Field>
          <Field label={t("order.field.note")} error={err("note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={1} value={form.values.note} disabled={form.readOnly} onChange={(e) => form.set("note", e.target.value)} />}
          </Field>
        </div>
      </Card>
      <Card title={t("request.form.lines")}>
        <Table>
          <thead>
            <tr>
              <Th>{t("request.line.description")}</Th>
              <Th numeric>{t("request.line.quantity")}</Th>
              <Th>{t("request.line.unit")}</Th>
              <Th numeric>{t("quote.field.unit_price")}</Th>
              <Th>{t("quote.field.vat_rate")}</Th>
              <Th>{t("request.line.cost_code")}</Th>
              <Th>
                <span className="sr-only">{t("common.delete")}</span>
              </Th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l, i) => {
              const n = i + 1;
              return (
                <Tr key={l.key}>
                  <Td>
                    <Input aria-label={`${t("request.line.description")} ${n}`} value={l.description} maxLength={300} disabled={fixed} onChange={(e) => setLine(l.key, { description: e.target.value })} />
                  </Td>
                  <Td numeric>
                    <MoneyInput aria-label={`${t("request.line.quantity")} ${n}`} value={l.quantity} places={3} minPlaces={0} currency={null} disabled={form.readOnly} onValueChange={(v) => setLine(l.key, { quantity: v })} />
                  </Td>
                  <Td>
                    <Input aria-label={`${t("request.line.unit")} ${n}`} value={l.unit} maxLength={16} disabled={fixed} onChange={(e) => setLine(l.key, { unit: e.target.value })} />
                  </Td>
                  <Td numeric>
                    <MoneyInput aria-label={`${t("quote.field.unit_price")} ${n}`} value={l.unit_price} places={4} disabled={fixed} onValueChange={(v) => setLine(l.key, { unit_price: v })} />
                  </Td>
                  <Td>
                    <Select aria-label={`${t("quote.field.vat_rate")} ${n}`} value={l.vat_rate} disabled={fixed} onValueChange={(v) => setLine(l.key, { vat_rate: v })} options={VAT_RATES.map((r) => ({ value: r, label: vatLabel(r) }))} />
                  </Td>
                  <Td>
                    <Select aria-label={`${t("request.line.cost_code")} ${n}`} value={l.cost_code_id || undefined} disabled={fixed} onValueChange={(v) => setLine(l.key, { cost_code_id: v })} options={codeOptions} />
                  </Td>
                  <Td>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      aria-label={`${t("common.delete")} ${n}`}
                      icon={<Trash2 className="size-4" aria-hidden />}
                      disabled={fixed || lines.length === 1}
                      onClick={() => setLines((prev) => prev.filter((x) => x.key !== l.key))}
                    />
                  </Td>
                </Tr>
              );
            })}
          </tbody>
        </Table>
        {!fixed && (
          <div className="mt-3">
            <Button type="button" variant="ghost" size="sm" icon={<Plus className="size-4" aria-hidden />} disabled={lines.length >= 200} onClick={() => setLines((prev) => [...prev, blankLine()])}>
              {t("request.line.add")}
            </Button>
          </div>
        )}
        {lineError && (
          <p role="alert" className="mt-2 text-sm text-danger">
            {tx(lineError)}
          </p>
        )}
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(order ? `/procurement/orders/${order.id}` : "/procurement/orders")}>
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
        {t("order.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

/** /procurement/orders/new */
export function NewOrder() {
  const { t } = useI18n();
  return (
    <Page title={t("order.form.title.create")} back="/procurement/orders">
      <FormBody />
    </Page>
  );
}

/** /procurement/orders/:id/edit */
export function OrderEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useOrder(id);
  return (
    <Page title={t("order.form.title.edit")} back={`/procurement/orders/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.order.id} detail={detail.data} />
      )}
    </Page>
  );
}
