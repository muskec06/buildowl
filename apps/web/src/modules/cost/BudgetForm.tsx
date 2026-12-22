import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { Button, Card, EmptyState, Field, MoneyInput, MoneyText, Skeleton, Table, Td, Textarea, Th, Tr, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { BudgetImport } from "./BudgetImport";
import { indent, useCodeTree } from "./parts";

type Detail = Schemas["BudgetDetailOut"];

const schema = z.object({ description: z.string().max(2000, "form.too_long") });

/** Cent-exact sum of Decimal strings (display only; the server computes the real total). */
function sumCents(values: string[]): string {
  let cents = 0n;
  for (const v of values) {
    if (!v) continue;
    const [whole = "0", frac = ""] = v.split(".");
    const sign = whole.startsWith("-") ? -1n : 1n;
    cents += sign * (BigInt(whole.replace("-", "") || "0") * 100n + BigInt((frac + "00").slice(0, 2)));
  }
  const abs = cents < 0n ? -cents : cents;
  return `${cents < 0n ? "-" : ""}${abs / 100n}.${String(abs % 100n).padStart(2, "0")}`;
}

/**
 * Budget amounts per cost code. `base` fills the table: the draft itself, or — for a new
 * budget — the current approved budget, which the new one then revises.
 */
function FormBody({ budget, base }: { budget?: Detail; base: Detail | null }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current } = useProject();
  const tree = useCodeTree();
  const readOnly = Boolean(budget && budget.budget.status !== "draft");
  const form = useForm(schema, { description: budget?.budget.description ?? "" }, { readOnly });
  const [amounts, setAmounts] = useState<Record<string, string>>(() =>
    Object.fromEntries((base?.lines ?? []).map((l) => [l.cost_code_id, l.amount])),
  );
  const [linesError, setLinesError] = useState(false);
  const [saving, setSaving] = useState(false);
  const total = useMemo(() => sumCents(Object.values(amounts)), [amounts]);

  async function save() {
    const values = form.validate();
    const lines = Object.entries(amounts)
      .filter(([, amount]) => amount !== "")
      .map(([cost_code_id, amount]) => ({ cost_code_id, amount }));
    setLinesError(lines.length === 0);
    if (!values || lines.length === 0 || form.readOnly) return;
    const headers = { "Idempotency-Key": form.writeKey() };
    const description = values.description.trim() || null;
    setSaving(true);
    try {
      let id: string;
      if (!budget) {
        const body = { project_id: current?.id ?? "", revision_of: base?.budget.id ?? null, description, lines };
        id = (await call(api.POST("/api/v1/cost/budgets", { body: body as Schemas["BudgetCreate"], headers }))).budget.id;
      } else {
        await call(
          api.PATCH("/api/v1/cost/budgets/{budget_id}", {
            params: { path: { budget_id: budget.budget.id } },
            body: { description, lines } as Schemas["BudgetUpdate"],
            headers,
          }),
        );
        id = budget.budget.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["cost"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/cost/budgets/${id}`);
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
      {!budget && base && (
        <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">
          {t("budget.revision_hint", { number: base.budget.number_series ?? "—" })}
        </p>
      )}
      <Card title={t("request.form.general")}>
        <Field label={t("request.field.description")} error={form.errors.description ? tx(form.errors.description) : undefined} optional={t("common.optional")}>
          {(p) => <Textarea {...p} rows={1} value={form.values.description} disabled={form.readOnly} onChange={(e) => form.set("description", e.target.value)} />}
        </Field>
      </Card>
      <Card title={t("budget.form.lines")}>
        <p className="mb-2 text-xs text-fg-muted">{t("budget.form.hint")}</p>
        {!form.readOnly && current && <BudgetImport projectId={budget?.budget.project_id ?? current.id} onApply={setAmounts} />}
        <Table aria-label={t("budget.form.lines")}>
          <thead>
            <tr>
              <Th>{t("request.line.cost_code")}</Th>
              <Th numeric>{t("budget.field.amount")}</Th>
            </tr>
          </thead>
          <tbody>
            {tree.map((c) => (
              <Tr key={c.id}>
                <Td>
                  <span className={indent(c.depth)}>
                    {c.code} {c.name}
                  </span>
                </Td>
                <Td numeric>
                  <MoneyInput
                    aria-label={`${t("budget.field.amount")} ${c.code}`}
                    value={amounts[c.id] ?? ""}
                    disabled={form.readOnly}
                    onValueChange={(v) => setAmounts((prev) => ({ ...prev, [c.id]: v }))}
                  />
                </Td>
              </Tr>
            ))}
            <Tr>
              <Td>
                <span className="font-semibold">{t("cost.summary.total")}</span>
              </Td>
              <Td numeric>
                <span className="font-semibold">
                  <MoneyText value={total} />
                </span>
              </Td>
            </Tr>
          </tbody>
        </Table>
        {linesError && (
          <p role="alert" className="mt-2 text-sm text-danger">
            {t("budget.lines.empty")}
          </p>
        )}
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly || (!budget && !current)}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(budget ? `/cost/budgets/${budget.budget.id}` : "/cost/budgets")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("budget.list.title")}
      </Link>
      <PageTitle>{title}</PageTitle>
      {children}
    </div>
  );
}

export function useBudget(id: string) {
  return useQuery({
    queryKey: ["document-owner", "cost-budget", id],
    queryFn: () => call(api.GET("/api/v1/cost/budgets/{budget_id}", { params: { path: { budget_id: id } } })),
  });
}

export function useCurrentBudget(projectId: string | undefined) {
  return useQuery({
    queryKey: ["cost", "budget", projectId],
    queryFn: () => call(api.GET("/api/v1/cost/budget", { params: { query: { project_id: projectId ?? "" } } })),
    enabled: Boolean(projectId),
  });
}

/** /cost/budgets/new — the first budget, or a revision of the current one. */
export function NewBudget() {
  const { t } = useI18n();
  const { current } = useProject();
  const base = useCurrentBudget(current?.id);
  return (
    <Page title={t(base.data ? "budget.form.title.revise" : "budget.form.title.create")} back="/cost/budgets">
      {!current ? (
        <EmptyState title={t("shell.project.none")} />
      ) : base.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody base={base.data ?? null} />
      )}
    </Page>
  );
}

/** /cost/budgets/:id/edit */
export function BudgetEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = useBudget(id);
  return (
    <Page title={t("budget.form.title.edit")} back={`/cost/budgets/${id}`}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !detail.data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={detail.data.budget.id} budget={detail.data} base={detail.data} />
      )}
    </Page>
  );
}
