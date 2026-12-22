import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2 } from "lucide-react";
import { useCallback, useState } from "react";
import { z } from "zod";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { Badge, Button, Checkbox, Dialog, Field, Input, Select, useToast } from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

export type Account = Schemas["AccountOut"];
type Role = Schemas["RoleOut"];
type ProjectRole = Schemas["ProjectRole"];

/** Roles of the organization; the built-in ones have translated names. */
export function useRoles() {
  const { tx } = useI18n();
  const query = useQuery({ queryKey: ["admin", "roles"], queryFn: () => call(api.GET("/api/v1/admin/roles")), staleTime: 5 * 60_000 });
  const roles = query.data;
  const roleName = useCallback(
    (code: string) => {
      const key = `role.${code}`;
      const name = tx(key);
      return name === key ? (roles?.find((r) => r.code === code)?.name ?? code) : name;
    },
    [roles, tx],
  );
  return { roles: roles ?? [], roleName };
}

/** 16 characters without look-alikes (0/O, 1/l), in groups that are easy to read out. */
export function makePassword(): string {
  const alphabet = "abcdefghjkmnpqrstuvwxyz23456789ABCDEFGHJKMNPQRSTUVWXYZ"; // 54 characters
  const out: string[] = [];
  while (out.length < 16) {
    for (const byte of crypto.getRandomValues(new Uint8Array(32))) {
      if (byte < 216 && out.length < 16) out.push(alphabet[byte % 54]!); // 216 = 4 × 54: no bias
    }
  }
  return out.join("").replace(/(.{4})(?=.)/g, "$1-");
}

const email = z.string().trim().max(320, "form.too_long").regex(/^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;.]+$/, "form.invalid");
const schema = z.object({
  display_name: z.string().trim().min(1, "form.required").max(200, "form.too_long"),
  email,
  password: z.string(),
});

function PasswordField({ label, value, error, onChange }: { label: string; value: string; error?: string; onChange: (v: string) => void }) {
  const { t } = useI18n();
  return (
    <Field label={label} error={error} hint={t("admin.users.password.hint")}>
      {(p) => (
        <span className="flex gap-2">
          <Input {...p} className="flex-1" autoComplete="off" spellCheck={false} maxLength={512} value={value} onChange={(e) => onChange(e.target.value)} />
          <Button type="button" variant="secondary" onClick={() => onChange(makePassword())}>
            {t("admin.users.password.make")}
          </Button>
        </span>
      )}
    </Field>
  );
}

/** The project roles of one user: one line per project and role. */
function ProjectRoles({
  value,
  roles,
  projects,
  roleName,
  onChange,
}: {
  value: ProjectRole[];
  roles: Role[];
  projects: Schemas["ProjectAdminOut"][];
  roleName: (code: string) => string;
  onChange: (next: ProjectRole[]) => void;
}) {
  const { t } = useI18n();
  const label = (id: string) => {
    const p = projects.find((x) => x.id === id);
    return p ? `${p.code} — ${p.name}` : "?";
  };
  const used = new Set(value.map((v) => v.project_id));
  // A closed project stays selectable where it is already assigned.
  const options = projects.filter((p) => p.is_active || used.has(p.id)).map((p) => ({ value: p.id, label: label(p.id) }));
  const next = projects.find((p) => p.is_active && !used.has(p.id)) ?? projects.find((p) => p.is_active);
  const set = (index: number, change: Partial<ProjectRole>) => onChange(value.map((v, i) => (i === index ? { ...v, ...change } : v)));
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium text-fg">{t("admin.users.project_roles")}</legend>
      {value.length === 0 && <p className="text-xs text-fg-muted">{t("admin.users.project_roles.none")}</p>}
      {value.map((v, i) => (
        <div key={i} className="flex items-center gap-2">
          <div className="min-w-0 flex-1">
            <Select aria-label={`${t("admin.users.project")} ${i + 1}`} value={v.project_id} onValueChange={(x) => set(i, { project_id: x })} options={options} />
          </div>
          <div className="w-36 shrink-0">
            <Select aria-label={`${t("admin.users.role")} ${i + 1}`} value={v.role} onValueChange={(x) => set(i, { role: x })} options={roles.map((r) => ({ value: r.code, label: roleName(r.code) }))} />
          </div>
          <Button type="button" size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${label(v.project_id)}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => onChange(value.filter((_, x) => x !== i))} />
        </div>
      ))}
      {next && (
        <Button type="button" size="sm" variant="secondary" icon={<Plus className="size-4" aria-hidden />} onClick={() => onChange([...value, { project_id: next.id, role: roles.some((r) => r.code === "viewer") ? "viewer" : (roles[0]?.code ?? "") }])}>
          {t("admin.users.project_roles.add")}
        </Button>
      )}
    </fieldset>
  );
}

type Action = "close" | "totp" | "password";

/** Actions on an existing account; the ones that end access ask first. */
function AccountActions({ account }: { account: Account }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const [asking, setAsking] = useState<Action | null>(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const params = { path: { user_id: account.id } };

  async function run(request: () => Promise<unknown>, done: MessageKey = "admin.saved") {
    setBusy(true);
    setError(null);
    try {
      await request();
      await client.invalidateQueries({ queryKey: ["admin", "users"] });
      toast({ tone: "success", title: t(done) });
      setAsking(null);
      setPassword("");
    } catch (e) {
      setError(tx(`error.${e instanceof ApiError ? e.code : "network"}`));
    } finally {
      setBusy(false);
    }
  }
  const setActive = (is_active: boolean) => run(() => call(api.PATCH("/api/v1/admin/users/{user_id}", { params, body: { is_active } })));
  const confirm = () => {
    if (asking === "close") return setActive(false);
    if (asking === "totp") return run(() => call(api.POST("/api/v1/admin/users/{user_id}/totp-reset", { params })));
    return run(() => call(api.POST("/api/v1/admin/users/{user_id}/password", { params, body: { password } })), "admin.users.password.done");
  };
  const ask = (action: Action) => {
    setError(null);
    setAsking(action);
  };
  const LABELS = { close: "admin.users.close", totp: "admin.users.totp.reset", password: "admin.users.password.give" } as const;

  return (
    <section aria-label={t("admin.users.account")} className="space-y-3 border-t border-border pt-4">
      <h3 className="text-sm font-medium text-fg">{t("admin.users.account")}</h3>
      {asking ? (
        <div className="space-y-3 rounded-md bg-muted p-3">
          <p className="text-sm text-fg">
            {asking === "close" ? t("admin.users.close.confirm") : asking === "totp" ? t("admin.users.totp.confirm") : t("admin.users.password.body", { name: account.display_name })}
          </p>
          {asking === "password" && <PasswordField label={t("admin.users.password.new")} value={password} onChange={setPassword} />}
          <div className="flex justify-end gap-2">
            <Button type="button" size="sm" variant="ghost" onClick={() => setAsking(null)}>
              {t("common.cancel")}
            </Button>
            <Button type="button" size="sm" variant={asking === "password" ? "primary" : "danger"} loading={busy} onClick={() => void confirm()}>
              {t(LABELS[asking])}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {account.locked && (
            <Button type="button" size="sm" variant="secondary" loading={busy} onClick={() => void run(() => call(api.POST("/api/v1/admin/users/{user_id}/unlock", { params })))}>
              {t("admin.users.unlock")}
            </Button>
          )}
          <Button type="button" size="sm" variant="secondary" onClick={() => ask("password")}>
            {t("admin.users.password.give")}
          </Button>
          {account.totp_enabled && (
            <Button type="button" size="sm" variant="secondary" onClick={() => ask("totp")}>
              {t("admin.users.totp.reset")}
            </Button>
          )}
          {account.is_active ? (
            <Button type="button" size="sm" variant="secondary" onClick={() => ask("close")}>
              {t("admin.users.close")}
            </Button>
          ) : (
            <Button type="button" size="sm" variant="secondary" loading={busy} onClick={() => void setActive(true)}>
              {t("admin.users.open")}
            </Button>
          )}
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </section>
  );
}

export function UserDialog({
  account,
  own,
  roles,
  projects,
  onClose,
}: {
  account: Account | null;
  own: boolean;
  roles: Role[];
  projects: Schemas["ProjectAdminOut"][];
  onClose: () => void;
}) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const { roleName } = useRoles();
  const [orgRoles, setOrgRoles] = useState(account?.roles ?? []);
  const [projectRoles, setProjectRoles] = useState<ProjectRole[]>(account?.project_roles ?? []);
  const [saving, setSaving] = useState(false);
  const form = useForm(
    account ? schema : schema.extend({ password: z.string().min(10, "error.weak_password") }),
    { display_name: account?.display_name ?? "", email: account?.email ?? "", password: "" },
    { codeFields: { duplicate_email: "email", weak_password: "password" } },
  );
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);

  async function save() {
    const values = form.validate();
    if (!values) return;
    const common = { display_name: values.display_name, email: values.email, roles: orgRoles, project_roles: projectRoles };
    setSaving(true);
    try {
      if (account) await call(api.PATCH("/api/v1/admin/users/{user_id}", { params: { path: { user_id: account.id } }, body: common }));
      else await call(api.POST("/api/v1/admin/users", { body: { ...common, password: values.password } }));
      await client.invalidateQueries({ queryKey: ["admin", "users"] });
      if (own) void client.invalidateQueries({ queryKey: ["me"] }).then(() => client.invalidateQueries({ queryKey: ["shell"] }));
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
      title={t(account ? "admin.users.edit" : "admin.users.new")}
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
      <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); void save(); }}>
        {account && !account.is_active && <Badge>{t("admin.users.status.closed")}</Badge>}
        <Field label={t("admin.users.name")} error={err("display_name")}>
          {(p) => <Input {...p} maxLength={200} autoComplete="off" value={form.values.display_name} onChange={(e) => form.set("display_name", e.target.value)} />}
        </Field>
        <Field label={t("admin.users.email")} error={err("email")}>
          {(p) => <Input {...p} type="email" maxLength={320} autoComplete="off" value={form.values.email} onChange={(e) => form.set("email", e.target.value)} />}
        </Field>
        {!account && <PasswordField label={t("admin.users.password")} value={form.values.password} error={err("password")} onChange={(v) => form.set("password", v)} />}
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-fg">{t("admin.users.roles")}</legend>
          <p className="text-xs text-fg-muted">{t("admin.users.roles.hint")}</p>
          {roles.map((r) => {
            const hint = tx(`role.${r.code}.hint`);
            return (
              <div key={r.code}>
                <Checkbox
                  label={roleName(r.code)}
                  checked={orgRoles.includes(r.code)}
                  onChange={(e) => setOrgRoles(e.target.checked ? [...orgRoles, r.code] : orgRoles.filter((x) => x !== r.code))}
                />
                {hint !== `role.${r.code}.hint` && <p className="ml-6 text-xs text-fg-muted">{hint}</p>}
              </div>
            );
          })}
        </fieldset>
        <ProjectRoles value={projectRoles} roles={roles} projects={projects} roleName={roleName} onChange={setProjectRoles} />
        {form.formError && (
          <p role="alert" className="text-sm text-danger">
            {tx(form.formError)}
          </p>
        )}
        <button type="submit" hidden />
      </form>
      <div className="mt-4">{account && (own ? <p className="text-xs text-fg-muted">{t("admin.users.own")}</p> : <AccountActions account={account} />)}</div>
    </Dialog>
  );
}
