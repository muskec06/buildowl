import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { Button, Card, Dialog, Field, MoneyInput, Select, Skeleton, Table, Td, Th, Tr, compareDecimal, formatMoney, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";

type Plan = Schemas["ApprovalPlanOut"];
type Rule = { id: number; sequence: number; role: string; min: string; max: string; valid: { min: boolean; max: boolean } };
const MAX_STEPS = 5;

/** Role names are data; the base roles have translations. */
function useRoleName() {
  const { tx } = useI18n();
  return (role: { code: string; name: string }) => (tx(`role.${role.code}`) === `role.${role.code}` ? role.name : tx(`role.${role.code}`));
}

function useRangeText() {
  const { t, locale } = useI18n();
  return (min: string | null, max: string | null) => {
    if (min !== null && max !== null) return t("approval_rules.between", { min: formatMoney(min, locale), max: formatMoney(max, locale) });
    if (min !== null) return t("approval_rules.above", { min: formatMoney(min, locale) });
    if (max !== null) return t("approval_rules.up_to", { max: formatMoney(max, locale) });
    return "";
  };
}

/** What stops the rules from being saved, as an i18n key per rule id. */
export function ruleProblems(rules: Rule[]): Map<number, string> {
  const found = new Map<number, string>();
  const seen = new Set<string>();
  for (const r of rules) {
    const key = `${r.sequence}:${r.role}`;
    if (!r.role) found.set(r.id, "approval_rules.role.missing");
    else if (seen.has(key)) found.set(r.id, "approval_rules.duplicate");
    else if (!r.valid.min || !r.valid.max) found.set(r.id, "form.invalid");
    else if (r.min && r.max && compareDecimal(r.min, r.max) >= 0) found.set(r.id, "approval_rules.range");
    seen.add(key);
  }
  return found;
}

function RulesDialog({ plan, onClose }: { plan: Plan; onClose: () => void }) {
  const { t, tx } = useI18n();
  const roleName = useRoleName();
  const client = useQueryClient();
  const toast = useToast();
  const [rules, setRules] = useState<Rule[]>(() =>
    plan.rules.map((r, id) => ({ id, sequence: r.sequence, role: r.role, min: r.min_amount ?? "", max: r.max_amount ?? "", valid: { min: true, max: true } })),
  );
  const [problems, setProblems] = useState(new Map<number, string>());
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const change = (id: number, part: Partial<Rule>) => {
    setProblems(new Map());
    setRules((all) => all.map((r) => (r.id === id ? { ...r, ...part } : r)));
  };
  const steps = Math.min(MAX_STEPS, Math.max(1, ...rules.map((r) => r.sequence + 1)));
  const stepOptions = Array.from({ length: Math.max(steps, ...rules.map((r) => r.sequence)) }, (_, i) => ({ value: String(i + 1), label: t("approval_rules.step_n", { n: i + 1 }) }));

  async function save() {
    const found = ruleProblems(rules);
    setProblems(found);
    if (found.size > 0) return;
    setSaving(true);
    setError(null);
    try {
      const body = { doc_type: plan.doc_type, rules: rules.map((r) => ({ sequence: r.sequence, role: r.role, min_amount: r.min || null, max_amount: r.max || null })) };
      await call(api.PUT("/api/v1/admin/approval-rules", { body }));
      await client.invalidateQueries({ queryKey: ["admin", "approval-rules"] });
      toast({ tone: "success", title: t("admin.saved") });
      onClose();
    } catch (e) {
      setError(`error.${e instanceof ApiError ? e.code : "network"}`);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={tx(plan.label_key)}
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
      <div className="space-y-4">
        <p className="text-sm text-fg-muted">{t(plan.has_amount ? "approval_rules.help" : "approval_rules.help.no_amount")}</p>
        {rules.map((r, i) => (
          <fieldset key={r.id} className="space-y-3 rounded-md border border-border p-3">
            <legend className="px-1 text-sm font-medium">{t("approval_rules.rule_n", { n: i + 1 })}</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t("approval_rules.step")}>
                {(p) => <Select {...p} value={String(r.sequence)} onValueChange={(v) => change(r.id, { sequence: Number(v) })} options={stepOptions} />}
              </Field>
              <Field label={t("admin.users.role")}>
                {(p) => <Select {...p} value={r.role} onValueChange={(role) => change(r.id, { role })} options={plan.roles.map((x) => ({ value: x.code, label: roleName(x) }))} />}
              </Field>
              {plan.has_amount && (
                <>
                  <Field label={t("approval_rules.min")} optional={t("common.optional")}>
                    {(p) => <MoneyInput {...p} value={r.min} onValueChange={(min, ok) => change(r.id, { min, valid: { ...r.valid, min: ok } })} />}
                  </Field>
                  <Field label={t("approval_rules.max")} optional={t("common.optional")}>
                    {(p) => <MoneyInput {...p} value={r.max} onValueChange={(max, ok) => change(r.id, { max, valid: { ...r.valid, max: ok } })} />}
                  </Field>
                </>
              )}
            </div>
            {problems.has(r.id) && (
              <p role="alert" className="text-sm text-danger">
                {tx(problems.get(r.id)!)}
              </p>
            )}
            <Button size="sm" variant="ghost" icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setRules((all) => all.filter((x) => x.id !== r.id))}>
              {t("approval_rules.remove")}
            </Button>
          </fieldset>
        ))}
        {rules.length === 0 && <p className="text-sm">{t("approval_rules.none")}</p>}
        <Button
          size="sm"
          variant="secondary"
          icon={<Plus className="size-4" aria-hidden />}
          onClick={() => setRules((all) => [...all, { id: Math.max(-1, ...all.map((x) => x.id)) + 1, sequence: 1, role: "", min: "", max: "", valid: { min: true, max: true } }])}
        >
          {t("approval_rules.add")}
        </Button>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {tx(error)}
          </p>
        )}
      </div>
    </Dialog>
  );
}

/** /admin/approval-rules — who approves which document, in which order and up to which amount. */
export function AdminApprovalRules() {
  const { t, tx } = useI18n();
  const roleName = useRoleName();
  const range = useRangeText();
  const list = useQuery({ queryKey: ["admin", "approval-rules"], queryFn: () => call(api.GET("/api/v1/admin/approval-rules")) });
  const [editing, setEditing] = useState<Plan | null>(null);
  return (
    <>
      <AdminHeading title={t("admin.approval_rules")} />
      <p className="text-sm text-fg-muted">{t("approval_rules.intro")}</p>
      <Card>
        {list.isPending ? (
          <Skeleton className="h-48 w-full" />
        ) : list.isError ? (
          <p className="text-sm text-danger">{t("list.error")}</p>
        ) : (
          <Table aria-label={t("admin.approval_rules")}>
            <thead>
              <Tr>
                <Th>{t("approval_rules.document")}</Th>
                <Th>{t("approval_rules.rules")}</Th>
                <Th>{t("structure.actions")}</Th>
              </Tr>
            </thead>
            <tbody>
              {list.data.map((plan) => (
                <Tr key={plan.doc_type}>
                  <Td>{tx(plan.label_key)}</Td>
                  <Td>
                    {plan.rules.length === 0 ? (
                      <span className="text-fg-muted">{t("approval_rules.none")}</span>
                    ) : (
                      <ul className="space-y-0.5">
                        {plan.rules.map((r) => {
                          const role = plan.roles.find((x) => x.code === r.role);
                          const limits = range(r.min_amount, r.max_amount);
                          return (
                            <li key={`${r.sequence}:${r.role}`}>
                              {t("approval_rules.step_n", { n: r.sequence })}: {role ? roleName(role) : r.role}
                              {limits && <span className="text-fg-muted"> · {limits}</span>}
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </Td>
                  <Td>
                    <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${tx(plan.label_key)}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(plan)} />
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      {editing && <RulesDialog plan={editing} onClose={() => setEditing(null)} />}
    </>
  );
}
