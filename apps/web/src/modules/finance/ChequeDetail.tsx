import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import {
  Button,
  Card,
  DateInput,
  DateText,
  EmptyState,
  Field,
  MoneyText,
  Select,
  Skeleton,
  Table,
  Td,
  Textarea,
  Th,
  Tr,
  useToast,
} from "@/design";
import { useI18n } from "@/i18n";

import { useChequePayments } from "./ChequeForm";
import { ChequeStatusBadge, type ChequeStatus } from "./parts";

type Cheque = Schemas["ChequeOut"];
const NONE = "__none__";

function Move({ cheque, onDone }: { cheque: Cheque; onDone: () => void }) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const parties = useParties();
  const [target, setTarget] = useState<ChequeStatus | null>(null);
  const [on, setOn] = useState({ value: "", ok: true });
  const [party, setParty] = useState("");
  const [payment, setPayment] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const key = useRef(idempotencyKey());
  const endorsing = target === "endorsed";
  const payments = useChequePayments(cheque.project_id ?? "", endorsing ? party : "");

  if (cheque.next_statuses.length === 0) return <p className="text-sm text-fg-muted">{t("cheque.move.closed")}</p>;

  function choose(status: ChequeStatus) {
    setTarget(status);
    setParty("");
    setPayment("");
    setError(null);
    key.current = idempotencyKey();
  }

  async function save() {
    if (!target || !on.ok) return;
    if (endorsing && !party) {
      setError("form.required");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await call(
        api.POST("/api/v1/finance/cheques/{cheque_id}/status", {
          params: { path: { cheque_id: cheque.id } },
          body: {
            status: target,
            on: on.value || null,
            party_id: endorsing ? party : null,
            payment_id: endorsing && payment ? payment : null,
            note: note.trim() || null,
          },
          headers: { "Idempotency-Key": key.current },
        }),
      );
      toast({ tone: "success", title: t("cheque.move.done") });
      setTarget(null);
      setNote("");
      setOn({ value: "", ok: true });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? `error.${e.code}` : "error.network");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("cheque.move.title")}>
        {cheque.next_statuses.map((s) => (
          <Button key={s} type="button" size="sm" variant={target === s ? "primary" : "secondary"} aria-pressed={target === s} onClick={() => choose(s)}>
            {t(`cheque.status.${s}`)}
          </Button>
        ))}
      </div>
      {target && (
        <form
          noValidate
          className="grid gap-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
        >
          <p className="text-sm font-semibold text-fg sm:col-span-2">{t("cheque.move.to", { status: t(`cheque.status.${target}`) })}</p>
          <Field label={t("cheque.move.on")} hint={t("cheque.move.on_hint")} optional={t("common.optional")}>
            {(p) => <DateInput {...p} value={on.value} onValueChange={(value, ok) => setOn({ value, ok })} />}
          </Field>
          {endorsing && (
            <>
              <Field label={t("cheque.move.party")} error={error === "form.required" ? tx(error) : undefined}>
                {(p) => (
                  <Select
                    {...p}
                    value={party || undefined}
                    onValueChange={(v) => {
                      setParty(v);
                      setPayment("");
                    }}
                    options={parties.parties.map((x) => ({ value: x.id, label: x.name }))}
                  />
                )}
              </Field>
              <Field label={t("cheque.field.payment")} optional={t("common.optional")}>
                {(p) => (
                  <Select
                    {...p}
                    value={payment || NONE}
                    onValueChange={(v) => setPayment(v === NONE ? "" : v)}
                    options={[{ value: NONE, label: t("cheque.payment.none") }, ...payments.map(({ value, label }) => ({ value, label }))]}
                  />
                )}
              </Field>
            </>
          )}
          <Field label={t("cheque.field.note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={1} value={note} onChange={(e) => setNote(e.target.value)} />}
          </Field>
          {error && error !== "form.required" && (
            <p role="alert" className="text-sm text-danger sm:col-span-2">
              {tx(error)}
            </p>
          )}
          <div className="flex gap-2 sm:col-span-2">
            <Button type="submit" loading={saving}>
              {t("common.save")}
            </Button>
            <Button type="button" variant="ghost" onClick={() => setTarget(null)}>
              {t("common.cancel")}
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}

/** /finance/cheques/:id */
export function ChequeDetail() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const { can } = useProject();
  const client = useQueryClient();
  const parties = useParties();
  const detail = useQuery({
    queryKey: ["finance", "cheque", id],
    queryFn: () => call(api.GET("/api/v1/finance/cheques/{cheque_id}", { params: { path: { cheque_id: id } } })),
  });

  if (detail.error) {
    const missing = detail.error instanceof ApiError && detail.error.status === 404;
    return <EmptyState title={t(missing ? "error.not_found" : "list.error")} />;
  }
  if (!detail.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  const { cheque, history } = detail.data;
  const title = [t("cheque.doc"), cheque.cheque_no, parties.name(cheque.party_id)].filter(Boolean).join(" — ");
  const field = (label: string, value: ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <Link to="/finance/cheques" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("cheque.list.title")}
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold text-fg">{title}</h1>
        <ChequeStatusBadge status={cheque.status} overdue={cheque.overdue} />
      </div>
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {field(t("cheque.field.direction"), t(`cheque.direction.${cheque.direction}`))}
        {field(t("cheque.field.due_date"), <DateText value={cheque.due_date} />)}
        {field(t("cheque.field.amount"), <MoneyText value={cheque.amount} />)}
        {field(t("cheque.field.bank"), cheque.bank)}
        {field(t("cheque.field.drawer"), cheque.drawer)}
        {field(
          t("cheque.field.payment"),
          cheque.payment_id ? (
            <Link to={`/finance/payments/${cheque.payment_id}`} className="text-brand hover:underline">
              {t("finance.doc.payment")}
            </Link>
          ) : (
            t("cheque.payment.none")
          ),
        )}
        {field(t("cheque.field.note"), cheque.note ?? "—")}
      </dl>
      {can("finance.cheque.write") && (
        <Card title={t("cheque.move.title")}>
          <Move cheque={cheque} onDone={() => void client.invalidateQueries({ queryKey: ["finance"] })} />
        </Card>
      )}
      <Card title={t("cheque.history")}>
        <Table>
          <thead>
            <tr>
              <Th>{t("cheque.history.on")}</Th>
              <Th>{t("cheque.history.from")}</Th>
              <Th>{t("cheque.history.to")}</Th>
              <Th>{t("cheque.field.party")}</Th>
              <Th>{t("cheque.field.note")}</Th>
            </tr>
          </thead>
          <tbody>
            {history.map((e, i) => (
              <Tr key={`${e.recorded_at}-${i}`}>
                <Td>
                  <DateText value={e.on} />
                </Td>
                <Td>{e.from_status ? t(`cheque.status.${e.from_status}`) : t("cheque.history.created")}</Td>
                <Td>{t(`cheque.status.${e.to_status}`)}</Td>
                <Td>{e.party_id ? (parties.name(e.party_id) ?? "—") : "—"}</Td>
                <Td>{e.note ?? "—"}</Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  );
}
