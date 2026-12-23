import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { z } from "zod";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useMe } from "@/api/hooks";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import {
  Badge,
  Button,
  Card,
  DateInput,
  DateText,
  Dialog,
  EmptyState,
  Field,
  Input,
  PageTitle,
  Select,
  Skeleton,
  Table,
  Td,
  Th,
  Tr,
  todayIso,
  useToast,
  type Tone,
} from "@/design";
import { useI18n } from "@/i18n";

type Delegation = Schemas["DelegationOut"];

const MANAGE = "core.approvals.manage";
const TONE: Record<Delegation["state"], Tone> = { planned: "brand", active: "success", over: "neutral" };

const schema = z
  .object({
    user_id: z.string(),
    delegate_id: z.string().min(1, "form.required"),
    starts_on: z.string().min(1, "form.required"),
    ends_on: z.string().min(1, "form.required"),
    note: z.string().max(500, "form.too_long"),
  });

function NewDeputy({ me, manager, onClose }: { me: string; manager: boolean; onClose: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [saving, setSaving] = useState(false);
  const people = useQuery({ queryKey: ["approvals", "people"], queryFn: () => call(api.GET("/api/v1/approvals/people")) });
  const form = useForm(
    schema,
    { user_id: me, delegate_id: "", starts_on: todayIso(), ends_on: "", note: "" },
    { codeFields: { delegation_dates: "ends_on", delegation_person: "delegate_id", nothing_to_delegate: manager ? "user_id" : "" } },
  );
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const options = (people.data ?? []).map((p) => ({ value: p.id, label: p.name }));

  async function save() {
    const values = form.validate();
    if (!values) return;
    setSaving(true);
    try {
      await call(
        api.POST("/api/v1/approvals/delegations", {
          body: { ...values, note: values.note.trim() || null },
          headers: { "Idempotency-Key": form.writeKey() },
        }),
      );
      await client.invalidateQueries({ queryKey: ["approvals", "delegations"] });
      toast({ tone: "success", title: t("delegation.saved") });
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
      title={t("delegation.new")}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button loading={saving} onClick={() => void save()}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <form noValidate className="space-y-3" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        {manager && (
          <Field label={t("delegation.owner")} error={err("user_id")}>
            {(p) => <Select {...p} value={form.values.user_id} onValueChange={(v) => form.set("user_id", v)} options={options} />}
          </Field>
        )}
        <Field label={t("delegation.deputy")} error={err("delegate_id")}>
          {(p) => (
            <Select
              {...p}
              value={form.values.delegate_id}
              placeholder={t("delegation.choose")}
              onValueChange={(v) => form.set("delegate_id", v)}
              options={options.filter((o) => o.value !== form.values.user_id)}
            />
          )}
        </Field>
        <Field label={t("delegation.from")} error={err("starts_on")}>
          {(p) => <DateInput {...p} value={form.values.starts_on} onValueChange={(v, ok) => form.set("starts_on", v, ok)} />}
        </Field>
        <Field label={t("delegation.to")} error={err("ends_on")}>
          {(p) => <DateInput {...p} value={form.values.ends_on} onValueChange={(v, ok) => form.set("ends_on", v, ok)} />}
        </Field>
        <Field label={t("delegation.note")} error={err("note")}>
          {(p) => <Input {...p} maxLength={500} value={form.values.note} onChange={(e) => form.set("note", e.target.value)} />}
        </Field>
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
        <button type="submit" hidden />
      </form>
    </Dialog>
  );
}

function EndDeputy({ item, onClose }: { item: Delegation; onClose: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  async function end() {
    setBusy(true);
    try {
      await call(api.POST("/api/v1/approvals/delegations/{delegation_id}/end", { params: { path: { delegation_id: item.id } } }));
      await client.invalidateQueries({ queryKey: ["approvals"] });
      toast({ tone: "success", title: t("delegation.ended") });
      onClose();
    } catch (e) {
      toast({ tone: "danger", title: tx(`error.${e instanceof ApiError ? e.code : "network"}`) });
      setBusy(false);
    }
  }
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t("delegation.end")}
      description={t("delegation.end.confirm", { deputy: item.delegate_name, owner: item.user_name })}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button variant="danger" loading={busy} onClick={() => void end()}>
            {t("delegation.end")}
          </Button>
        </>
      }
    >
      {null}
    </Dialog>
  );
}

/** /approvals/deputies — who decides approvals while the approver is away. Managers of the
    approval rules see and set everybody's. */
export function Deputies() {
  const { t } = useI18n();
  const { canOrg } = useProject();
  const manager = canOrg(MANAGE);
  const me = useMe();
  const [adding, setAdding] = useState(false);
  const [ending, setEnding] = useState<Delegation | null>(null);
  const list = useQuery({
    queryKey: ["approvals", "delegations", manager],
    queryFn: () => call(api.GET("/api/v1/approvals/delegations", { params: { query: { everyone: manager } } })),
  });
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <Link to="/approvals" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("approvals.title")}
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("delegation.title")}</PageTitle>
        <Button icon={<Plus className="size-4" aria-hidden />} disabled={!me.data} onClick={() => setAdding(true)}>
          {t("delegation.new")}
        </Button>
      </div>
      <p className="max-w-prose text-sm text-fg-muted">{t("delegation.body")}</p>
      <Card>
        {list.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : list.isError ? (
          <EmptyState title={t("list.error")} action={<Button onClick={() => void list.refetch()}>{t("list.retry")}</Button>} />
        ) : list.data.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("delegation.empty")}</p>
        ) : (
          <Table aria-label={t("delegation.title")}>
            <thead>
              <Tr>
                <Th>{t("delegation.owner")}</Th>
                <Th>{t("delegation.deputy")}</Th>
                <Th>{t("delegation.from")}</Th>
                <Th>{t("delegation.to")}</Th>
                <Th>{t("delegation.note")}</Th>
                <Th>{t("admin.users.status")}</Th>
                <Th>{t("structure.actions")}</Th>
              </Tr>
            </thead>
            <tbody>
              {list.data.map((d) => (
                <Tr key={d.id}>
                  <Td>{d.user_name}</Td>
                  <Td>{d.delegate_name}</Td>
                  <Td>
                    <DateText value={d.starts_on} />
                  </Td>
                  <Td>
                    <DateText value={d.ends_on} />
                  </Td>
                  <Td>{d.note ?? "—"}</Td>
                  <Td>
                    <Badge tone={TONE[d.state]}>{t(`delegation.state.${d.state}`)}</Badge>
                  </Td>
                  <Td>
                    {d.can_end && (
                      <Button size="sm" variant="ghost" aria-label={`${t("delegation.end")} — ${d.delegate_name}`} onClick={() => setEnding(d)}>
                        {t("delegation.end")}
                      </Button>
                    )}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      {adding && me.data && <NewDeputy me={me.data.id} manager={manager} onClose={() => setAdding(false)} />}
      {ending && <EndDeputy item={ending} onClose={() => setEnding(null)} />}
    </div>
  );
}
