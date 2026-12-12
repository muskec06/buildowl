import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { useProject } from "@/app/project";
import { useCostCodes } from "@/app/reference";
import { Button, Card, Dialog, EmptyState, Field, Input, Select, Skeleton, Table, Td, Th, Tr, formatDecimal, useToast } from "@/design";
import { useI18n } from "@/i18n";

type Location = Schemas["LocationOut"];
type WorkItem = Schemas["WorkItemOut"];
type Kind = "locations" | "work-items";
const NONE = "__none__";

/** Rows in tree order (parent before children) with their depth. */
export function treeRows<T extends { id: string; parent_id: string | null }>(rows: T[]): { row: T; depth: number }[] {
  const children = new Map<string | null, T[]>();
  const ids = new Set(rows.map((r) => r.id));
  for (const r of rows) {
    const parent = r.parent_id && ids.has(r.parent_id) ? r.parent_id : null;
    children.set(parent, [...(children.get(parent) ?? []), r]);
  }
  const out: { row: T; depth: number }[] = [];
  const walk = (parent: string | null, depth: number) => {
    for (const r of children.get(parent) ?? []) {
      out.push({ row: r, depth });
      walk(r.id, depth + 1);
    }
  };
  walk(null, 0);
  return out;
}

/** "12.500" → "12.5"; empty stays empty (inputs show what was stored, without trailing zeros). */
const plain = (v: string | null | undefined) => (v ? (v.includes(".") ? v.replace(/0+$/, "").replace(/\.$/, "") : v) : "");
const decimal = (places: number) =>
  z.string().refine((v) => v.trim() === "" || new RegExp(`^\\d+([.,]\\d{0,${places}})?$`).test(v.trim()), "structure.number.invalid");
const toDecimal = (v: string) => (v.trim() === "" ? null : v.trim().replace(",", "."));

const schema = z.object({
  code: z.string().trim().min(1, "form.required").max(64, "form.too_long"),
  name: z.string().trim().min(1, "form.required").max(300, "form.too_long"),
  parent_id: z.string(),
  kind: z.string().max(32, "form.too_long"),
  unit: z.string().max(16, "form.too_long"),
  quantity: decimal(3),
  weight: decimal(6),
  cost_code_id: z.string(),
  location_id: z.string(),
});

function useStructure(kind: Kind, projectId: string | undefined) {
  return useQuery({
    queryKey: ["reference", kind, projectId],
    queryFn: (): Promise<(Location | WorkItem)[]> =>
      kind === "locations"
        ? call(api.GET("/api/v1/projects/{project_id}/locations", { params: { path: { project_id: projectId! } } }))
        : call(api.GET("/api/v1/projects/{project_id}/work-items", { params: { path: { project_id: projectId! } } })),
    enabled: Boolean(projectId),
  });
}

function EditDialog({
  kind,
  projectId,
  record,
  rows,
  locations,
  onClose,
}: {
  kind: Kind;
  projectId: string;
  record: (Location & WorkItem) | null;
  rows: { id: string; parent_id: string | null; code: string; name: string }[];
  locations: Location[];
  onClose: () => void;
}) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const costCodes = useCostCodes();
  const [key] = useState(idempotencyKey);
  const [saving, setSaving] = useState(false);
  const form = useForm(
    schema,
    {
      code: record?.code ?? "",
      name: record?.name ?? "",
      parent_id: record?.parent_id ?? NONE,
      kind: record?.kind ?? "",
      unit: record?.unit ?? "",
      quantity: plain(record?.quantity),
      weight: plain(record?.weight),
      cost_code_id: record?.cost_code_id ?? NONE,
      location_id: record?.location_id ?? NONE,
    },
    { codeFields: { duplicate_code: "code", invalid_parent: "parent_id" } },
  );
  const v = form.values;
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const pick = (x: string) => (x === NONE ? null : x);
  // A record cannot move under itself or its descendants.
  const below = new Set<string>();
  if (record) {
    below.add(record.id);
    let grew = true;
    while (grew) {
      grew = false;
      for (const r of rows) {
        if (r.parent_id && below.has(r.parent_id) && !below.has(r.id)) {
          below.add(r.id);
          grew = true;
        }
      }
    }
  }

  async function save() {
    const values = form.validate();
    if (!values) return;
    const common = { code: values.code.trim(), name: values.name.trim(), parent_id: pick(values.parent_id) };
    const headers = { "Idempotency-Key": key };
    setSaving(true);
    try {
      if (kind === "locations") {
        const body = { ...common, kind: values.kind.trim() || null, sort_order: record?.sort_order ?? 0 };
        if (record) await call(api.PATCH("/api/v1/locations/{location_id}", { params: { path: { location_id: record.id } }, body, headers }));
        else await call(api.POST("/api/v1/projects/{project_id}/locations", { params: { path: { project_id: projectId } }, body, headers }));
      } else {
        const body = {
          ...common,
          unit: values.unit.trim() || null,
          quantity: toDecimal(values.quantity),
          weight: toDecimal(values.weight),
          cost_code_id: pick(values.cost_code_id),
          location_id: pick(values.location_id),
        };
        if (record) await call(api.PATCH("/api/v1/work-items/{item_id}", { params: { path: { item_id: record.id } }, body, headers }));
        else await call(api.POST("/api/v1/projects/{project_id}/work-items", { params: { path: { project_id: projectId } }, body, headers }));
      }
      await client.invalidateQueries({ queryKey: ["reference", kind, projectId] });
      void client.invalidateQueries({ queryKey: ["site", "progress"] });
      toast({ tone: "success", title: t("structure.saved") });
      onClose();
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const options = (list: { id: string; code: string; name: string }[]) => [{ value: NONE, label: "—" }, ...list.map((r) => ({ value: r.id, label: `${r.code} ${r.name}` }))];
  const title = t(kind === "locations" ? (record ? "structure.location.edit" : "structure.location.add") : record ? "structure.item.edit" : "structure.item.add");
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={title}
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
      <form noValidate className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        <Field label={t("structure.field.code")} error={err("code")}>
          {(p) => <Input {...p} maxLength={kind === "locations" ? 32 : 64} value={v.code} onChange={(e) => form.set("code", e.target.value)} />}
        </Field>
        <Field label={t("structure.field.parent")} error={err("parent_id")} optional={t("common.optional")}>
          {(p) => <Select {...p} value={v.parent_id} onValueChange={(x) => form.set("parent_id", x)} options={options(rows.filter((r) => !below.has(r.id)))} />}
        </Field>
        <div className="sm:col-span-2">
          <Field label={t("structure.field.name")} error={err("name")}>
            {(p) => <Input {...p} maxLength={300} value={v.name} onChange={(e) => form.set("name", e.target.value)} />}
          </Field>
        </div>
        {kind === "locations" ? (
          <Field label={t("structure.field.kind")} optional={t("common.optional")} error={err("kind")}>
            {(p) => <Input {...p} maxLength={32} value={v.kind} onChange={(e) => form.set("kind", e.target.value)} />}
          </Field>
        ) : (
          <>
            <Field label={t("structure.field.unit")} optional={t("common.optional")} error={err("unit")}>
              {(p) => <Input {...p} maxLength={16} value={v.unit} onChange={(e) => form.set("unit", e.target.value)} />}
            </Field>
            <Field label={t("structure.field.quantity")} optional={t("common.optional")} error={err("quantity")}>
              {(p) => <Input {...p} inputMode="decimal" value={v.quantity} onChange={(e) => form.set("quantity", e.target.value)} />}
            </Field>
            <Field label={t("structure.field.weight")} optional={t("common.optional")} error={err("weight")} hint={t("structure.field.weight_hint")}>
              {(p) => <Input {...p} inputMode="decimal" value={v.weight} onChange={(e) => form.set("weight", e.target.value)} />}
            </Field>
            <Field label={t("site.field.cost_code")} optional={t("common.optional")}>
              {(p) => <Select {...p} value={v.cost_code_id} onValueChange={(x) => form.set("cost_code_id", x)} options={options(costCodes.codes)} />}
            </Field>
            <Field label={t("site.field.location")} optional={t("common.optional")}>
              {(p) => <Select {...p} value={v.location_id} onValueChange={(x) => form.set("location_id", x)} options={options(locations)} />}
            </Field>
          </>
        )}
        {form.formError && (
          <p role="alert" className="text-sm text-danger sm:col-span-2">
            {tx(form.formError)}
          </p>
        )}
      </form>
    </Dialog>
  );
}

function Section({ kind, projectId, editable, locations }: { kind: Kind; projectId: string; editable: boolean; locations: Location[] }) {
  const { t, tx, locale } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const list = useStructure(kind, projectId);
  const [editing, setEditing] = useState<(Location & WorkItem) | "new" | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const title = t(kind === "locations" ? "structure.locations" : "structure.items");
  const rows = (list.data ?? []) as (Location & WorkItem)[];

  async function remove(row: { id: string; code: string }) {
    setDeleting(row.id);
    try {
      if (kind === "locations") await call(api.DELETE("/api/v1/locations/{location_id}", { params: { path: { location_id: row.id } } }));
      else await call(api.DELETE("/api/v1/work-items/{item_id}", { params: { path: { item_id: row.id } } }));
      await client.invalidateQueries({ queryKey: ["reference", kind, projectId] });
      toast({ tone: "success", title: t("structure.deleted") });
    } catch (error) {
      toast({ tone: "danger", title: tx(`error.${error instanceof ApiError ? error.code : "network"}`) });
    } finally {
      setDeleting(null);
    }
  }

  return (
    <Card
      title={title}
      actions={
        editable ? (
          <Button size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t(kind === "locations" ? "structure.location.add" : "structure.item.add")}
          </Button>
        ) : undefined
      }
    >
      {list.isPending ? (
        <Skeleton className="h-24 w-full" />
      ) : list.isError ? (
        <p className="text-sm text-danger">{t("list.error")}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-fg-muted">{t(kind === "locations" ? "structure.locations.empty" : "structure.items.empty")}</p>
      ) : (
        <Table aria-label={title}>
          <thead>
            <Tr>
              <Th>{t("structure.field.code")}</Th>
              <Th>{t("structure.field.name")}</Th>
              {kind === "work-items" ? (
                <>
                  <Th numeric>{t("structure.field.quantity")}</Th>
                  <Th numeric>{t("structure.field.weight")}</Th>
                </>
              ) : (
                <Th>{t("structure.field.kind")}</Th>
              )}
              {editable && <Th>{t("structure.actions")}</Th>}
            </Tr>
          </thead>
          <tbody>
            {treeRows(rows).map(({ row, depth }) => (
              <Tr key={row.id}>
                <Td>
                  <span style={{ paddingInlineStart: `${depth * 1.25}rem` }} className="font-medium">
                    {row.code}
                  </span>
                </Td>
                <Td>{row.name}</Td>
                {kind === "work-items" ? (
                  <>
                    <Td numeric>{row.quantity ? `${formatDecimal(row.quantity, locale, 3)}${row.unit ? ` ${row.unit}` : ""}` : "—"}</Td>
                    <Td numeric>{row.weight ? formatDecimal(row.weight, locale, 4) : "—"}</Td>
                  </>
                ) : (
                  <Td>{row.kind ?? "—"}</Td>
                )}
                {editable && (
                  <Td>
                    <span className="flex gap-1">
                      <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${row.code}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(row)} />
                      <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${row.code}`} loading={deleting === row.id} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => void remove(row)} />
                    </span>
                  </Td>
                )}
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
      {editing && (
        <EditDialog kind={kind} projectId={projectId} record={editing === "new" ? null : editing} rows={rows} locations={locations} onClose={() => setEditing(null)} />
      )}
    </Card>
  );
}

/** /structure — the current project's places and work items (codes, plan quantity, weight). */
export function ProjectStructure() {
  const { t } = useI18n();
  const { current, can } = useProject();
  const locations = useStructure("locations", current?.id);
  if (!current) return <EmptyState title={t("shell.project.none")} />;
  const editable = can("core.structure.write");
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div>
        <h1 className="text-xl font-semibold text-fg">{t("structure.title")}</h1>
        <p className="text-sm text-fg-muted">{t("structure.intro")}</p>
      </div>
      <Section kind="locations" projectId={current.id} editable={editable} locations={(locations.data ?? []) as Location[]} />
      <Section kind="work-items" projectId={current.id} editable={editable} locations={(locations.data ?? []) as Location[]} />
    </div>
  );
}
