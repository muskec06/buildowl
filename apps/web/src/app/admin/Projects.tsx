import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { z } from "zod";

import { api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { Badge, Button, Card, Checkbox, Dialog, Field, Input, Skeleton, Table, Td, Th, Tr, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";

type Project = Schemas["ProjectAdminOut"];

const schema = z.object({
  code: z.string().trim().min(1, "form.required").max(32, "form.too_long"),
  name: z.string().trim().min(1, "form.required").max(200, "form.too_long"),
  is_active: z.boolean(),
});

export function useAdminProjects() {
  return useQuery({ queryKey: ["admin", "projects"], queryFn: () => call(api.GET("/api/v1/admin/projects")) });
}

function ProjectDialog({ project, onClose }: { project: Project | null; onClose: () => void }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [saving, setSaving] = useState(false);
  const form = useForm(
    schema,
    { code: project?.code ?? "", name: project?.name ?? "", is_active: project?.is_active ?? true },
    { codeFields: { duplicate_code: "code" } },
  );
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  async function save() {
    const values = form.validate();
    if (!values) return;
    setSaving(true);
    try {
      if (project) await call(api.PATCH("/api/v1/admin/projects/{project_id}", { params: { path: { project_id: project.id } }, body: values }));
      else {
        const body = { code: values.code, name: values.name };
        await call(api.POST("/api/v1/admin/projects", { body, headers: { "Idempotency-Key": form.writeKey() } }));
      }
      await client.invalidateQueries({ queryKey: ["admin", "projects"] });
      void client.invalidateQueries({ queryKey: ["shell"] });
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
      title={t(project ? "admin.projects.edit" : "admin.projects.new")}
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
        <Field label={t("admin.projects.code")} error={err("code")}>
          {(p) => <Input {...p} maxLength={32} value={form.values.code} onChange={(e) => form.set("code", e.target.value)} />}
        </Field>
        <Field label={t("admin.projects.name")} error={err("name")}>
          {(p) => <Input {...p} maxLength={200} value={form.values.name} onChange={(e) => form.set("name", e.target.value)} />}
        </Field>
        {project && (
          <div>
            <Checkbox label={t("admin.projects.active")} checked={form.values.is_active} onChange={(e) => form.set("is_active", e.target.checked)} />
            <p className="mt-1 text-xs text-fg-muted">{t("admin.projects.active.hint")}</p>
          </div>
        )}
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

/** /admin/projects — add, rename and close projects. */
export function AdminProjects() {
  const { t } = useI18n();
  const list = useAdminProjects();
  const [editing, setEditing] = useState<Project | "new" | null>(null);
  return (
    <>
      <AdminHeading
        title={t("admin.projects")}
        action={
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t("admin.projects.new")}
          </Button>
        }
      />
      <Card>
        {list.isPending ? (
          <Skeleton className="h-24 w-full" />
        ) : list.isError ? (
          <p className="text-sm text-danger">{t("list.error")}</p>
        ) : list.data.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("admin.projects.empty")}</p>
        ) : (
          <Table aria-label={t("admin.projects")}>
            <thead>
              <Tr>
                <Th>{t("admin.projects.code")}</Th>
                <Th>{t("admin.projects.name")}</Th>
                <Th>{t("admin.users.status")}</Th>
                <Th>{t("structure.actions")}</Th>
              </Tr>
            </thead>
            <tbody>
              {list.data.map((p) => (
                <Tr key={p.id}>
                  <Td>
                    <span className="font-medium">{p.code}</span>
                  </Td>
                  <Td>{p.name}</Td>
                  <Td>
                    <Badge tone={p.is_active ? "success" : "neutral"}>{t(p.is_active ? "admin.projects.open" : "admin.projects.closed")}</Badge>
                  </Td>
                  <Td>
                    <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${p.code}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(p)} />
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      {editing && <ProjectDialog project={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </>
  );
}
