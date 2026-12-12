import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import {
  Badge,
  Button,
  Card,
  DateInput,
  DateText,
  Dialog,
  Field,
  MoneyInput,
  MoneyText,
  Stat,
  StatusBadge,
  Table,
  Td,
  Textarea,
  Th,
  Tr,
  todayIso,
  useToast,
} from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

export type Closeout = Schemas["CloseoutOut"];
export type FinalAccount = Schemas["FinalAccountOut"];
type Status = "draft" | "pending" | "approved" | "cancelled";
export type CloseoutKind = "extra_work" | "retention_release" | "final_account";

/** Final account figures in reading order (contract → billed → retention → debt). */
export const FINAL_FIGURES = [
  "current_amount",
  "total_gross",
  "unbilled",
  "total_retention",
  "retention_released",
  "retention_held",
  "remaining_advance",
  "remaining_barter",
  "total_payable",
  "claim_payments",
  "remaining_debt",
  "release_payments",
  "release_debt",
  "balance",
] as const;

export const closeoutKey = (contractId: string) => ["contract", "closeout", contractId];

export function useCloseout(contractId: string, enabled = true) {
  return useQuery({
    enabled,
    queryKey: closeoutKey(contractId),
    queryFn: () => call(api.GET("/api/v1/contract/contracts/{contract_id}/closeout", { params: { path: { contract_id: contractId } } })),
  });
}

/** After any closeout change: the closeout lists, the contract summary and its claims. */
export function useRefreshCloseout() {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ["contract", "closeout"] }),
      client.invalidateQueries({ queryKey: ["document-owner", "contract"] }),
      client.invalidateQueries({ queryKey: ["contract", "closeout-record"] }),
    ]);
}

export function FinalAccountFigures({ account }: { account: FinalAccount }) {
  const { t } = useI18n();
  return (
    <div className="space-y-3">
      {account.notes.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {account.notes.map((n) => (
            <Badge key={n} tone="warning">
              {t(`contract.final.note.${n}` as MessageKey)}
            </Badge>
          ))}
        </div>
      )}
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {FINAL_FIGURES.map((key) => (
          <Stat key={key} label={t(`contract.final.${key}`)} value={<MoneyText value={account[key]} />} />
        ))}
      </dl>
    </div>
  );
}

const ISO = /^\d{4}-\d{2}-\d{2}$/;
const schema = z.object({
  date: z.string().regex(ISO, "form.required"),
  amount: z.string(),
  text: z.string().max(2000),
});

const DATE_LABEL: Record<CloseoutKind, MessageKey> = {
  extra_work: "contract.extra.order_date",
  retention_release: "contract.release.release_date",
  final_account: "contract.final.account_date",
};

/** New extra work order / retention release / final account (a draft; sent from its own page). */
export function CloseoutDialog({
  kind,
  contractId,
  releasable,
  onClose,
}: {
  kind: CloseoutKind;
  contractId: string;
  releasable?: string | null;
  onClose: () => void;
}) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const refresh = useRefreshCloseout();
  const [saving, setSaving] = useState(false);
  const form = useForm(schema, { date: todayIso(), amount: "", text: "" }, { codeFields: { contract_release_exceeds: "amount" } });
  const v = form.values;
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  async function save() {
    const values = form.validate();
    if (!values) return;
    const amount = values.amount.trim();
    if (kind !== "final_account" && (!amount || Number(amount) === 0 || (kind === "retention_release" && Number(amount) < 0))) {
      form.set("amount", values.amount, false);
      return;
    }
    if (kind === "extra_work" && !values.text.trim()) {
      form.set("text", values.text, false);
      return;
    }
    setSaving(true);
    const path = { params: { path: { contract_id: contractId } }, headers: { "Idempotency-Key": form.writeKey() } };
    const note = values.text.trim() || null;
    try {
      if (kind === "extra_work") {
        await call(api.POST("/api/v1/contract/contracts/{contract_id}/extra-works", { ...path, body: { order_date: values.date, amount, description: values.text.trim() } }));
      } else if (kind === "retention_release") {
        await call(api.POST("/api/v1/contract/contracts/{contract_id}/retention-releases", { ...path, body: { release_date: values.date, amount, note } }));
      } else {
        await call(api.POST("/api/v1/contract/contracts/{contract_id}/final-account", { ...path, body: { account_date: values.date, note } }));
      }
      form.succeeded();
      await refresh();
      toast({ tone: "success", title: t("contract.closeout.saved") });
      onClose();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t(`contract.closeout.new.${kind}`)}
      description={t(`contract.closeout.intro.${kind}`)}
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
      <form noValidate className="grid gap-3" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <Field label={t(DATE_LABEL[kind])} error={err("date")}>
          {(p) => <DateInput {...p} value={v.date} onValueChange={(x, ok) => form.set("date", x, ok)} />}
        </Field>
        {kind !== "final_account" && (
          <Field
            label={t("contract.closeout.amount")}
            hint={
              kind === "extra_work"
                ? t("contract.extra.amount_hint")
                : releasable != null
                  ? `${t("contract.release.releasable")}: ${releasable}`
                  : undefined
            }
            error={err("amount")}
          >
            {(p) => <MoneyInput {...p} value={v.amount} onValueChange={(x, ok) => form.set("amount", x, ok)} />}
          </Field>
        )}
        <Field
          label={t(kind === "extra_work" ? "contract.extra.description" : "contract.closeout.note")}
          optional={kind === "extra_work" ? undefined : t("common.optional")}
          error={err("text")}
        >
          {(p) => <Textarea {...p} rows={3} value={v.text} onChange={(e) => form.set("text", e.target.value)} />}
        </Field>
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
      </form>
    </Dialog>
  );
}

type Row = { id: string; date: string; number: string | null; amount: string | null; text: string | null; status: string };

function RowsTable({ label, rows, dateLabel, empty }: { label: string; rows: Row[]; dateLabel: string; empty: string }) {
  const { t } = useI18n();
  if (rows.length === 0) return <p className="text-sm text-fg-muted">{empty}</p>;
  return (
    <Table aria-label={label}>
      <thead>
        <tr>
          <Th>{dateLabel}</Th>
          <Th>{t("contract.field.document_no")}</Th>
          <Th numeric>{t("contract.closeout.amount")}</Th>
          <Th>{t("contract.closeout.note")}</Th>
          <Th>{t("contract.field.status")}</Th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <Tr key={r.id}>
            <Td>
              <Link to={`/contract/closeout/${r.id}`} className="text-brand hover:underline">
                <DateText value={r.date} />
              </Link>
            </Td>
            <Td>{r.number ?? "—"}</Td>
            <Td numeric>
              <MoneyText value={r.amount} />
            </Td>
            <Td className="max-w-xs truncate">{r.text ?? "—"}</Td>
            <Td>
              <StatusBadge status={r.status as Status} />
            </Td>
          </Tr>
        ))}
      </tbody>
    </Table>
  );
}

/** Contract page section: extra work orders, retention releases and the final account. */
export function CloseoutSection({ contractId, contractStatus }: { contractId: string; contractStatus: string }) {
  const { t } = useI18n();
  const { can } = useProject();
  // closeout records exist only on approved contracts (cancelling one with records is vetoed)
  const approved = contractStatus === "approved";
  const closeout = useCloseout(contractId, approved);
  const [open, setOpen] = useState<CloseoutKind | null>(null);
  const data = closeout.data;
  if (!approved || !data) return null;
  const frozen = data.final_account !== null && data.final_account !== undefined;
  const fa = data.final_account;
  const action = (kind: CloseoutKind, allowed: boolean) =>
    allowed && (
      <Button size="sm" variant="secondary" onClick={() => setOpen(kind)}>
        {t(`contract.closeout.new.${kind}`)}
      </Button>
    );
  return (
    <section className="space-y-3" aria-label={t("contract.closeout.title")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-base font-semibold text-fg">
          {t("contract.closeout.title")}
          {data.closed && <Badge tone="success">{t("contract.closeout.closed")}</Badge>}
        </h2>
        <div className="flex flex-wrap gap-2">
          {action("extra_work", approved && !frozen && can("contract.write"))}
          {action("retention_release", approved && can("contract.claim.write") && Number(data.totals.releasable ?? 0) > 0)}
          {action("final_account", approved && !frozen && can("contract.write"))}
        </div>
      </div>
      <Card title={t("contract.extra.title")}>
        <RowsTable
          label={t("contract.extra.title")}
          dateLabel={t("contract.extra.order_date")}
          empty={t("contract.extra.empty")}
          rows={data.extra_works.map((e) => ({ id: e.id, date: e.order_date, number: e.number_series, amount: e.amount, text: e.description, status: e.status }))}
        />
      </Card>
      <Card title={t("contract.release.title")}>
        <p className="mb-2 text-sm text-fg-muted">
          {t("contract.release.releasable")}: <MoneyText value={data.totals.releasable} />
        </p>
        <RowsTable
          label={t("contract.release.title")}
          dateLabel={t("contract.release.release_date")}
          empty={t("contract.release.empty")}
          rows={data.releases.map((r) => ({ id: r.id, date: r.release_date, number: r.number_series, amount: r.amount, text: r.note, status: r.status }))}
        />
      </Card>
      <Card title={t("contract.final.title")}>
        {fa ? (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Link to={`/contract/closeout/${fa.id}`} className="text-brand hover:underline">
                {fa.number_series ?? t("contract.doc.final_account")}
              </Link>
              <DateText value={fa.account_date} />
              <StatusBadge status={fa.status as Status} />
            </div>
            <FinalAccountFigures account={fa} />
          </div>
        ) : (
          <p className="text-sm text-fg-muted">{t("contract.final.empty")}</p>
        )}
      </Card>
      {open && (
        <CloseoutDialog
          kind={open}
          contractId={contractId}
          releasable={data.totals.releasable}
          onClose={() => setOpen(null)}
        />
      )}
    </section>
  );
}
