import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import {
  Badge, Button, Card, Checkbox, Dialog, Field, Input, MoneyInput, Select, Skeleton, Table, Td, Th, Tr,
  compareDecimal, formatDecimal, formatPercent, shiftDecimal, useToast,
} from "@/design";
import { useI18n, type Locale } from "@/i18n";

import { AdminHeading } from "./AdminLayout";
import { useAdminModules } from "./Modules";
import { useAdminProjects } from "./Projects";

type Setting = Schemas["SettingOut"];
const ORG = "__org__";
const trim = (v: string) => (v.includes(".") ? v.replace(/0+$/, "").replace(/\.$/, "") : v);
const decimals = (v: string) => trim(v).split(".")[1]?.length ?? 0;

function useSettingText() {
  const { t, tx, locale } = useI18n();
  return (s: Setting, value: string) => settingText(s, value, locale, t("setting.on"), t("setting.off"), tx);
}

function settingText(s: Setting, value: string, locale: Locale, on: string, off: string, tx: (key: string) => string): string {
  if (s.kind === "bool") return value === "1" ? on : off;
  if (s.kind === "codes") return value.split(",").map((c) => (tx(`${s.module}.criterion.${c}`) === `${s.module}.criterion.${c}` ? c : tx(`${s.module}.criterion.${c}`))).join(", ");
  if (!/^\d+(\.\d+)?$/.test(value)) return value; // written by hand
  if (s.kind === "rate") return formatPercent(value, locale, Math.max(0, decimals(value) - 2));
  return formatDecimal(value, locale, decimals(value));
}

function SettingDialog({ setting: s, projectId, onClose }: { setting: Setting; projectId: string | null; onClose: () => void }) {
  const { t, tx } = useI18n();
  const text = useSettingText();
  const client = useQueryClient();
  const toast = useToast();
  const own = projectId ? s.project_value : s.org_value;
  const inherited = projectId ? (s.org_value ?? s.default) : s.default;
  const start = own ?? inherited;
  const rate = s.kind === "rate";
  const [value, setValue] = useState(rate ? trim(shiftDecimal(start, 2)) : start);
  const [error, setError] = useState<string | undefined>();
  const [valid, setValid] = useState(true);
  const [saving, setSaving] = useState(false);

  async function send(next: string | null) {
    setSaving(true);
    try {
      await call(api.PUT("/api/v1/admin/settings", { body: { key: s.key, value: next, project_id: projectId } }));
      await client.invalidateQueries({ queryKey: ["admin", "settings"] });
      toast({ tone: "success", title: t("admin.saved") });
      onClose();
    } catch (e) {
      setError(tx(`error.${e instanceof ApiError ? e.code : "network"}`));
    } finally {
      setSaving(false);
    }
  }

  function save() {
    if (s.kind === "bool" || s.kind === "codes") return void send(value);
    if (!valid || value === "") return setError(t("form.invalid"));
    const next = rate ? trim(shiftDecimal(value, -2)) : trim(value);
    const top = s.maximum ?? (rate ? "1" : null);
    if (compareDecimal(next, s.minimum) < 0 || (top !== null && compareDecimal(next, top) > 0)) return setError(t("setting.range", { min: text(s, s.minimum), max: top === null ? "∞" : text(s, top) }));
    void send(next);
  }

  const label = tx(`setting.${s.key}`);
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={label}
      footer={
        <>
          {own !== null && (
            <Button variant="ghost" className="mr-auto" disabled={saving} onClick={() => void send(null)}>
              {t(projectId ? "setting.use_org" : "setting.use_default", { value: text(s, inherited) })}
            </Button>
          )}
          <Button variant="ghost" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button variant="primary" loading={saving} onClick={save}>
            {t("common.save")}
          </Button>
        </>
      }
    >
      <form noValidate className="space-y-3" onSubmit={(e) => { e.preventDefault(); save(); }}>
        <p className="text-sm text-fg-muted">{tx(`setting.${s.key}.hint`)}</p>
        {s.kind === "bool" ? (
          <>
            <Checkbox label={label} checked={value === "1"} onChange={(e) => setValue(e.target.checked ? "1" : "0")} />
            {error && <p role="alert" className="text-sm text-danger">{error}</p>}
          </>
        ) : (
          <Field label={t("setting.value")} error={error}>
            {(p) =>
              s.kind === "codes" ? (
                <Input {...p} maxLength={500} value={value} onChange={(e) => { setError(undefined); setValue(e.target.value); }} />
              ) : (
                <MoneyInput
                  {...p}
                  value={value}
                  places={s.kind === "int" ? 0 : 4}
                  minPlaces={0}
                  currency={rate ? "%" : null}
                  onValueChange={(v, ok) => { setError(undefined); setValid(ok); setValue(v); }}
                />
              )
            }
          </Field>
        )}
        <button type="submit" hidden />
      </form>
    </Dialog>
  );
}

/** /admin/settings — rates, limits and switches; for the organization or for one project. */
export function AdminSettings() {
  const { t, tx } = useI18n();
  const text = useSettingText();
  const projects = useAdminProjects();
  const modules = useAdminModules();
  const [scope, setScope] = useState(ORG);
  const [editing, setEditing] = useState<Setting | null>(null);
  const projectId = scope === ORG ? null : scope;
  const list = useQuery({
    queryKey: ["admin", "settings", projectId],
    queryFn: () => call(api.GET("/api/v1/admin/settings", { params: { query: { project_id: projectId } } })),
  });
  const groups = new Map<string, Setting[]>();
  for (const s of list.data ?? []) groups.set(s.module, [...(groups.get(s.module) ?? []), s]);
  const groupTitle = (name: string) => {
    const module = modules.data?.find((m) => m.name === name);
    return module ? tx(module.label_key) : t("setting.core");
  };

  return (
    <>
      <AdminHeading
        title={t("admin.settings")}
        action={
          <div className="w-full sm:w-64">
            <Select
              aria-label={t("setting.scope")}
              value={scope}
              onValueChange={setScope}
              options={[{ value: ORG, label: t("setting.scope.org") }, ...(projects.data ?? []).map((p) => ({ value: p.id, label: `${p.code} — ${p.name}` }))]}
            />
          </div>
        }
      />
      <p className="text-sm text-fg-muted">{t(projectId ? "setting.intro.project" : "setting.intro")}</p>
      {list.isPending ? (
        <Skeleton className="h-48 w-full" />
      ) : list.isError ? (
        <p className="text-sm text-danger">{t("list.error")}</p>
      ) : (
        [...groups].map(([module, rows]) => (
          <Card key={module} title={groupTitle(module)}>
            <Table aria-label={groupTitle(module)}>
              <thead>
                <Tr>
                  <Th>{t("setting.name")}</Th>
                  <Th>{t("setting.value")}</Th>
                  <Th>{t("setting.source")}</Th>
                  <Th>{t("structure.actions")}</Th>
                </Tr>
              </thead>
              <tbody>
                {rows.map((s) => {
                  const value = s.project_value ?? s.org_value ?? s.default;
                  const source = s.project_value !== null ? "project" : s.org_value !== null && s.org_value !== s.default ? "org" : "default";
                  return (
                    <Tr key={s.key}>
                      <Td>{tx(`setting.${s.key}`)}</Td>
                      <Td>
                        <span className="font-medium">{text(s, value)}</span>
                      </Td>
                      <Td>
                        <Badge tone={source === "default" ? "neutral" : "brand"}>{t(`setting.source.${source}`)}</Badge>
                      </Td>
                      <Td>
                        <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${tx(`setting.${s.key}`)}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(s)} />
                      </Td>
                    </Tr>
                  );
                })}
              </tbody>
            </Table>
          </Card>
        ))
      )}
      {editing && <SettingDialog setting={editing} projectId={projectId} onClose={() => setEditing(null)} />}
    </>
  );
}
