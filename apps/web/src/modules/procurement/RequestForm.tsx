import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, Save, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useCostCodes } from "@/app/reference";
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

type Detail = Schemas["RequestDetailOut"];

const schema = z.object({
  request_date: z.string().min(1, "form.required"),
  needed_by: z.string(),
  description: z.string().max(2000, "form.too_long"),
});

type Values = z.input<typeof schema>;

/** One editable line; `key` keeps React rows stable while lines are added/removed. */
type Line = { key: number; description: string; quantity: string; unit: string; cost_code_id: string };

let nextKey = 1;
const blankLine = (): Line => ({ key: nextKey++, description: "", quantity: "", unit: "", cost_code_id: "" });

const lineComplete = (l: Line) => Boolean(l.description.trim() && l.quantity && l.unit.trim() && l.cost_code_id);

function FormBody({ detail }: { detail?: Detail }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const costCodes = useCostCodes();
  const request = detail?.request;
  const readOnly = Boolean(request && request.status !== "draft");
  const form = useForm(
    schema,
    {
      request_date: request?.request_date ?? "",
      needed_by: request?.needed_by ?? "",
      description: request?.description ?? "",
    },
    { readOnly },
  );
  const [lines, setLines] = useState<Line[]>(() =>
    detail
      ? detail.lines.map((l) => ({
          key: nextKey++,
          description: l.description,
          quantity: l.quantity,
          unit: l.unit,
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
    const used = lines.filter((l) => l.description || l.quantity || l.unit || l.cost_code_id);
    const linesOk = used.length > 0 && used.every(lineComplete);
    setLineError(linesOk ? null : "request.lines.incomplete");
    if (!values || !linesOk || form.readOnly) return;
    const body = {
      request_date: values.request_date,
      needed_by: values.needed_by || null,
      description: values.description.trim() || null,
      lines: used.map((l) => ({
        description: l.description.trim(),
        quantity: l.quantity,
        unit: l.unit.trim(),
        cost_code_id: l.cost_code_id,
      })),
    };
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (!request) {
        const created = await call(
          api.POST("/api/v1/procurement/requests", {
            body: { ...body, project_id: current?.id ?? "" } as Schemas["RequestCreate"],
            headers,
          }),
        );
        id = created.request.id;
      } else {
        await call(
          api.PATCH("/api/v1/procurement/requests/{request_id}", {
            params: { path: { request_id: request.id } },
            body: body as Schemas["RequestUpdate"],
            headers,
          }),
        );
        id = request.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["procurement"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/procurement/requests/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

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
      <Card title={t("request.form.general")}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label={t("request.field.request_date")} error={err("request_date")}>
            {(p) => <DateInput {...p} value={form.values.request_date} disabled={form.readOnly} onValueChange={(v, ok) => form.set("request_date", v, ok)} />}
          </Field>
          <Field label={t("request.field.needed_by")} error={err("needed_by")} optional={t("common.optional")}>
            {(p) => <DateInput {...p} value={form.values.needed_by} disabled={form.readOnly} onValueChange={(v, ok) => form.set("needed_by", v, ok)} />}
          </Field>
          <Field label={t("request.field.description")} error={err("description")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={1} value={form.values.description} disabled={form.readOnly} onChange={(e) => form.set("description", e.target.value)} />}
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
                    <Input
                      aria-label={`${t("request.line.description")} ${n}`}
                      value={l.description}
                      maxLength={300}
                      disabled={form.readOnly}
                      onChange={(e) => setLine(l.key, { description: e.target.value })}
                    />
                  </Td>
                  <Td numeric>
                    <MoneyInput
                      aria-label={`${t("request.line.quantity")} ${n}`}
                      value={l.quantity}
                      places={3}
                      minPlaces={0}
                      currency={null}
                      disabled={form.readOnly}
                      onValueChange={(v) => setLine(l.key, { quantity: v })}
                    />
                  </Td>
                  <Td>
                    <Input
                      aria-label={`${t("request.line.unit")} ${n}`}
                      value={l.unit}
                      maxLength={16}
                      disabled={form.readOnly}
                      onChange={(e) => setLine(l.key, { unit: e.target.value })}
                    />
                  </Td>
                  <Td>
                    <Select
                      aria-label={`${t("request.line.cost_code")} ${n}`}
                      value={l.cost_code_id || undefined}
                      disabled={form.readOnly}
                      onValueChange={(v) => setLine(l.key, { cost_code_id: v })}
                      options={codeOptions}
                    />
                  </Td>
                  <Td>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      aria-label={`${t("common.delete")} ${n}`}
                      icon={<Trash2 className="size-4" aria-hidden />}
                      disabled={form.readOnly || lines.length === 1}
                      onClick={() => setLines((prev) => prev.filter((x) => x.key !== l.key))}
                    />
                  </Td>
                </Tr>
              );
            })}
          </tbody>
        </Table>
        <div className="mt-3">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            icon={<Plus className="size-4" aria-hidden />}
            disabled={form.readOnly || lines.length >= 200}
            onClick={() => setLines((prev) => [...prev, blankLine()])}
          >
            {t("request.line.add")}
          </Button>
        </div>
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
        <Button type="button" variant="ghost" onClick={() => navigate(request ? `/procurement/requests/${request.id}` : "/procurement")}>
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
        {t("request.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

export function useRequest(id: string) {
  return useQuery({
    queryKey: ["document-owner", "procurement-request", id],
    queryFn: () => call(api.GET("/api/v1/procurement/requests/{request_id}", { params: { path: { request_id: id } } })),
  });
}

/** /procurement/requests/new */
export function NewRequest() {
  const { t } = useI18n();
  return (
    <Page title={t("request.form.title.create")} back="/procurement">
      <FormBody />
    </Page>
  );
}

/** /procurement/requests/:id/edit */
export function RequestEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useRequest(id);
  return (
    <Page title={t("request.form.title.edit")} back={`/procurement/requests/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.request.id} detail={detail.data} />
      )}
    </Page>
  );
}
