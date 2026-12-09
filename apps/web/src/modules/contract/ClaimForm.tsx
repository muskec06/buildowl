import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Save } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { changedFields } from "@/app/form/diff";
import { useForm } from "@/app/form/useForm";
import { Button, Card, DateInput, EmptyState, Field, Input, MoneyInput, Skeleton, Textarea } from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

import { ClaimBreakdown, Warnings } from "./claimParts";

type Claim = Schemas["ClaimOut"];
type Mode = "create" | "edit" | "correct";

const MONEY = ["gross", "barter", "other"] as const;
const MANUAL = [
  "retention_manual",
  "overhead_manual",
  "advance_offset_manual",
  "stamp_manual",
  "vat_manual",
  "withholding_manual",
] as const;

function schema(mode: Mode) {
  const text = z.string();
  return z.object({
    period_end: text.min(1, "form.required"),
    claim_no: text.max(32, "form.too_long"),
    gross: text.min(1, "form.required"),
    barter: text,
    other: text,
    other_note: text.max(500, "form.too_long"),
    note: text.max(2000, "form.too_long"),
    retention_manual: text,
    overhead_manual: text,
    advance_offset_manual: text,
    stamp_manual: text,
    vat_manual: text,
    withholding_manual: text,
    reason: mode === "correct" ? text.trim().min(1, "form.required").max(2000, "form.too_long") : text,
  });
}

type Values = z.input<ReturnType<typeof schema>>;

const EMPTY: Values = {
  period_end: "", claim_no: "", gross: "", barter: "", other: "", other_note: "", note: "",
  retention_manual: "", overhead_manual: "", advance_offset_manual: "", stamp_manual: "",
  vat_manual: "", withholding_manual: "", reason: "",
};

function fromClaim(c: Claim): Values {
  const out: Values = { ...EMPTY, period_end: c.period_end, claim_no: c.claim_no ?? "", other_note: c.other_note ?? "", note: c.note ?? "" };
  for (const m of MONEY) out[m] = c[m] ?? "";
  for (const m of MANUAL) out[m] = c[m] ?? "";
  return out;
}

/** Form values -> API body; empty manual field = no override (calc decides). */
function toBody(v: Values) {
  const body: Record<string, string | null> = {
    period_end: v.period_end || null,
    claim_no: v.claim_no.trim() || null,
    gross: v.gross || null,
    barter: v.barter || "0.00",
    other: v.other || "0.00",
    other_note: v.other_note.trim() || null,
    note: v.note.trim() || null,
  };
  for (const m of MANUAL) body[m] = v[m] || null;
  return body;
}

/** Debounced copy of a value (live preview without a request per keystroke). */
function useDebounced<T>(value: T, ms: number): T {
  const [out, setOut] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setOut(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return out;
}

function FormBody({ mode, contractId, claim }: { mode: Mode; contractId: string; claim?: Claim }) {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const initial = claim ? fromClaim(claim) : EMPTY;
  const readOnly = mode === "edit" && claim?.status !== "draft";
  const form = useForm(schema(mode), initial, { readOnly, serverPrefix: mode === "correct" ? "changes." : "" });
  const [saving, setSaving] = useState(false);
  const [showManual, setShowManual] = useState(MANUAL.some((m) => initial[m] !== ""));
  const err = (name: keyof Values) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  // Live preview: same calc as saving (D-095); the claim being edited is left out of totals.
  const body = toBody(form.values);
  const ready = Boolean(body.period_end && body.gross) && Object.keys(form.errors).length === 0;
  const previewBody = useDebounced(ready ? body : null, 300);
  const preview = useQuery({
    queryKey: ["claim-preview", contractId, claim?.id ?? null, previewBody],
    queryFn: () =>
      call(
        api.POST("/api/v1/contract/contracts/{contract_id}/claims/preview", {
          params: { path: { contract_id: contractId }, query: claim ? { replaces: claim.id } : {} },
          body: previewBody as Schemas["ClaimCreate"],
        }),
      ),
    enabled: previewBody !== null,
    placeholderData: keepPreviousData,
    retry: false,
  });

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly) return;
    const next = toBody(values);
    const headers = { "Idempotency-Key": form.writeKey() };
    setSaving(true);
    try {
      let id: string;
      if (mode === "create") {
        const created = await call(
          api.POST("/api/v1/contract/contracts/{contract_id}/claims", {
            params: { path: { contract_id: contractId } },
            body: next as Schemas["ClaimCreate"],
            headers,
          }),
        );
        id = created.claim.id;
      } else if (mode === "edit") {
        const diff = changedFields(toBody(initial), next);
        if (Object.keys(diff).length > 0) {
          await call(
            api.PATCH("/api/v1/contract/claims/{claim_id}", {
              params: { path: { claim_id: claim!.id } },
              body: diff as Schemas["ClaimUpdate"],
              headers,
            }),
          );
        }
        id = claim!.id;
      } else {
        const created = await call(
          api.POST("/api/v1/contract/claims/{claim_id}/correct", {
            params: { path: { claim_id: claim!.id } },
            body: { reason: values.reason.trim(), changes: changedFields(toBody(fromClaim(claim!)), next) as Schemas["ClaimUpdate"] },
            headers,
          }),
        );
        id = created.claim.id;
      }
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["contract"] });
      await client.invalidateQueries({ queryKey: ["document-owner"] });
      navigate(`/contract/claims/${id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const money = (name: (typeof MONEY)[number] | (typeof MANUAL)[number], optional: boolean, hint?: string) => (
    <Field label={t(`claim.field.${name}` as MessageKey)} error={err(name)} hint={hint} optional={optional ? t("common.optional") : undefined}>
      {(p) => <MoneyInput {...p} value={form.values[name]} disabled={form.readOnly} onValueChange={(v, ok) => form.set(name, v, ok)} />}
    </Field>
  );

  return (
    <form
      noValidate
      className="grid gap-4 lg:grid-cols-[1fr_22rem]"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <div className="space-y-4">
        {form.readOnly && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">{t("form.readonly")}</p>}
        {mode === "correct" && (
          <Card title={t("contract.form.correction")}>
            <Field label={t("doc.reason")} error={err("reason")}>
              {(p) => <Textarea {...p} rows={2} value={form.values.reason} onChange={(e) => form.set("reason", e.target.value)} />}
            </Field>
          </Card>
        )}
        <Card title={t("claim.form.period")}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("claim.field.period_end")} error={err("period_end")}>
              {(p) => <DateInput {...p} value={form.values.period_end} disabled={form.readOnly} onValueChange={(v, ok) => form.set("period_end", v, ok)} />}
            </Field>
            <Field label={t("claim.field.claim_no")} error={err("claim_no")} optional={t("common.optional")}>
              {(p) => <Input {...p} value={form.values.claim_no} maxLength={32} disabled={form.readOnly} onChange={(e) => form.set("claim_no", e.target.value)} />}
            </Field>
          </div>
        </Card>
        <Card title={t("claim.form.amounts")}>
          <div className="grid gap-4 sm:grid-cols-2">
            {money("gross", false, t("field.amount.hint"))}
            {money("barter", true)}
            {money("other", true)}
            <Field label={t("claim.field.other_note")} error={err("other_note")} optional={t("common.optional")}>
              {(p) => <Input {...p} value={form.values.other_note} disabled={form.readOnly} onChange={(e) => form.set("other_note", e.target.value)} />}
            </Field>
          </div>
        </Card>
        <Card
          title={t("claim.form.manual")}
          actions={
            <Button type="button" variant="ghost" size="sm" aria-expanded={showManual} onClick={() => setShowManual((s) => !s)}>
              {t(showManual ? "claim.form.manual.hide" : "claim.form.manual.show")}
            </Button>
          }
        >
          {showManual ? (
            <div className="grid gap-4 sm:grid-cols-2">{MANUAL.map((m) => <div key={m}>{money(m, true, t("claim.form.manual.hint"))}</div>)}</div>
          ) : (
            <p className="text-sm text-fg-muted">{t("claim.form.manual.body")}</p>
          )}
        </Card>
        <Card title={t("claim.field.note")}>
          <Field label={t("claim.field.note")} error={err("note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} rows={2} value={form.values.note} disabled={form.readOnly} onChange={(e) => form.set("note", e.target.value)} />}
          </Field>
        </Card>
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
        <div className="flex gap-2">
          <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={form.readOnly}>
            {t(mode === "correct" ? "contract.form.save_correction" : "common.save")}
          </Button>
          <Button type="button" variant="ghost" onClick={() => navigate(claim ? `/contract/claims/${claim.id}` : `/contract/${contractId}`)}>
            {t("common.cancel")}
          </Button>
        </div>
      </div>
      <aside className="space-y-3 lg:sticky lg:top-4 lg:self-start" aria-label={t("claim.preview")}>
        <ClaimBreakdown title={t("claim.preview")} calc={preview.data?.result ?? null} pending={preview.isFetching} />
        {preview.error && <p className="text-sm text-danger">{t("claim.preview.error")}</p>}
        <Warnings codes={preview.data?.warnings ?? []} />
      </aside>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: { to: string; label: string }; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-6xl space-y-4 p-6">
      <Link to={back.to} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {back.label}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

/** /contract/:id/claims/new */
export function NewClaim() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  return (
    <Page title={t("claim.form.title.create")} back={{ to: `/contract/${id}`, label: t("contract.doc.contract") }}>
      <FormBody mode="create" contractId={id} />
    </Page>
  );
}

/** /contract/claims/:claimId/edit and /correct */
export function ClaimEdit({ mode }: { mode: "edit" | "correct" }) {
  const { claimId = "" } = useParams();
  const { t } = useI18n();
  const detail = useQuery({
    queryKey: ["document-owner", "claim", claimId],
    queryFn: () => call(api.GET("/api/v1/contract/claims/{claim_id}", { params: { path: { claim_id: claimId } } })),
  });
  const claim = detail.data?.claim;
  return (
    <Page title={t(`claim.form.title.${mode}`)} back={{ to: `/contract/claims/${claimId}`, label: t("contract.doc.claim") }}>
      {detail.error ? (
        <EmptyState title={t("error.not_found")} />
      ) : !claim ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <FormBody key={claim.id} mode={mode} contractId={claim.contract_id} claim={claim} />
      )}
    </Page>
  );
}
