import { useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useCostCodes } from "@/app/reference";
import { treeRows } from "@/app/structure/ProjectStructure";
import { Button, Card, Dialog, Field, Input, Select, Skeleton, Table, Td, Th, Tr, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";

type CostCode = Schemas["CostCodeOut"];
const NONE = "__none__";

const schema = z.object({
  code: z.string().trim().min(1, "form.required").max(32, "form.too_long"),
  name: z.string().trim().min(1, "form.required").max(200, "form.too_long"),
  parent_id: z.string(),
});

function CostCodeDialog({ record, codes, onClose }: { record: CostCode | null; codes: CostCode[]; onClose: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [saving, setSaving] = useState(false);
  const form = useForm(
    schema,
    { code: record?.code ?? "", name: record?.name ?? "", parent_id: record?.parent_id ?? NONE },
    { codeFields: { duplicate_code: "code", invalid_parent: "parent_id" } },
  );
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const root = record !== null && record.parent_id === null; // a root stays a root
  const tree = treeRows(codes);
  const at = tree.findIndex((r) => r.row.id === record?.id);
  const end = at < 0 ? -1 : tree.findIndex((r, i) => i > at && r.depth <= (tree[at]?.depth ?? 0));
  const allowed = at < 0 ? tree : [...tree.slice(0, at), ...(end < 0 ? [] : tree.slice(end))];
  const options = allowed.map(({ row, depth }) => ({ value: row.id, label: `${"\u2003".repeat(depth)}${row.code} ${row.name}` }));

  async function save() {
    const values = form.validate();
    if (!values) return;
    const parent_id = values.parent_id === NONE ? null : values.parent_id;
    setSaving(true);
    try {
      if (record)
        await call(api.PATCH("/api/v1/cost-codes/{cost_code_id}", { params: { path: { cost_code_id: record.id } }, body: { code: values.code, name: values.name, ...(root ? {} : { parent_id }) } }));
      else await call(api.POST("/api/v1/cost-codes", { body: { code: values.code, name: values.name, parent_id }, headers: { "Idempotency-Key": form.writeKey() } }));
      await client.invalidateQueries({ queryKey: ["reference", "cost-codes"] });
      toast({ tone: "success", title: t("admin.saved") });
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
      title={t(record ? "admin.cost_codes.edit" : "admin.cost_codes.new")}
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
      <form noValidate className="space-y-3" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        {!root && (
          <Field label={t("structure.field.parent")} error={err("parent_id")} hint={record ? undefined : t("admin.cost_codes.parent.hint")}>
            {(p) => (
              <Select
                {...p}
                value={form.values.parent_id}
                onValueChange={(v) => form.set("parent_id", v)}
                options={record ? options : [{ value: NONE, label: t("admin.cost_codes.root") }, ...options]}
              />
            )}
          </Field>
        )}
        <Field label={t("structure.field.code")} error={err("code")}>
          {(p) => <Input {...p} maxLength={32} value={form.values.code} onChange={(e) => form.set("code", e.target.value)} />}
        </Field>
        <Field label={t("structure.field.name")} error={err("name")}>
          {(p) => <Input {...p} maxLength={200} value={form.values.name} onChange={(e) => form.set("name", e.target.value)} />}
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

/** /admin/cost-codes — the organization's cost code tree. */
export function AdminCostCodes() {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const { codes, isPending, isError } = useCostCodes();
  const [editing, setEditing] = useState<CostCode | "new" | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);

  async function remove(row: CostCode) {
    setDeleting(row.id);
    try {
      await call(api.DELETE("/api/v1/cost-codes/{cost_code_id}", { params: { path: { cost_code_id: row.id } } }));
      await client.invalidateQueries({ queryKey: ["reference", "cost-codes"] });
      toast({ tone: "success", title: t("structure.deleted") });
    } catch (error) {
      toast({ tone: "danger", title: tx(`error.${error instanceof ApiError ? error.code : "network"}`) });
    } finally {
      setDeleting(null);
    }
  }

  return (
    <>
      <AdminHeading
        title={t("admin.cost_codes")}
        action={
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t("admin.cost_codes.new")}
          </Button>
        }
      />
      <p className="text-sm text-fg-muted">{t("admin.cost_codes.intro")}</p>
      <Card>
        {isPending ? (
          <Skeleton className="h-48 w-full" />
        ) : isError ? (
          <p className="text-sm text-danger">{t("list.error")}</p>
        ) : codes.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("admin.cost_codes.empty")}</p>
        ) : (
          <Table aria-label={t("admin.cost_codes")}>
            <thead>
              <Tr>
                <Th>{t("structure.field.code")}</Th>
                <Th>{t("structure.field.name")}</Th>
                <Th>{t("structure.actions")}</Th>
              </Tr>
            </thead>
            <tbody>
              {treeRows(codes).map(({ row, depth }) => (
                <Tr key={row.id}>
                  <Td>
                    <span style={{ paddingInlineStart: `${depth * 1.25}rem` }} className="font-medium">
                      {row.code}
                    </span>
                  </Td>
                  <Td>{row.name}</Td>
                  <Td>
                    <span className="flex gap-1">
                      <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${row.code}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(row)} />
                      <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${row.code}`} loading={deleting === row.id} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => void remove(row)} />
                    </span>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      {editing && <CostCodeDialog record={editing === "new" ? null : editing} codes={codes} onClose={() => setEditing(null)} />}
    </>
  );
}
