import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { Badge, Button, Card, Dialog, Skeleton, Table, Td, Th, Tr, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";

type Module = Schemas["ModuleOut"];

export function useAdminModules() {
  return useQuery({ queryKey: ["admin", "modules"], queryFn: () => call(api.GET("/api/v1/admin/modules")) });
}

/** /admin/modules — switch modules on and off. */
export function AdminModules() {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const list = useAdminModules();
  const [closing, setClosing] = useState<Module | null>(null);
  const [saving, setSaving] = useState<string | null>(null);

  async function change(module: Module, enabled: boolean) {
    setSaving(module.name);
    try {
      await call(api.PUT("/api/v1/admin/modules", { body: { name: module.name, enabled } }));
      setClosing(null);
      toast({ tone: "success", title: t("admin.saved") });
      await client.invalidateQueries(); // menu, permissions, settings: all of it depends on the modules
    } catch (error) {
      toast({ tone: "danger", title: tx(`error.${error instanceof ApiError ? error.code : "network"}`) });
    } finally {
      setSaving(null);
    }
  }

  return (
    <>
      <AdminHeading title={t("admin.modules")} />
      <p className="text-sm text-fg-muted">{t("admin.modules.intro")}</p>
      <Card>
        {list.isPending ? (
          <Skeleton className="h-48 w-full" />
        ) : list.isError ? (
          <p className="text-sm text-danger">{t("list.error")}</p>
        ) : (
          <Table aria-label={t("admin.modules")}>
            <thead>
              <Tr>
                <Th>{t("admin.modules.name")}</Th>
                <Th>{t("admin.users.status")}</Th>
                <Th>{t("structure.actions")}</Th>
              </Tr>
            </thead>
            <tbody>
              {list.data.map((m) => (
                <Tr key={m.name}>
                  <Td>{tx(m.label_key)}</Td>
                  <Td>
                    <Badge tone={m.enabled ? "success" : "neutral"}>{t(m.enabled ? "setting.on" : "setting.off")}</Badge>
                  </Td>
                  <Td>
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={saving === m.name}
                      aria-label={`${t(m.enabled ? "admin.modules.close" : "admin.modules.open")} — ${tx(m.label_key)}`}
                      onClick={() => (m.enabled ? setClosing(m) : void change(m, true))}
                    >
                      {t(m.enabled ? "admin.modules.close" : "admin.modules.open")}
                    </Button>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
      {closing && (
        <Dialog
          open
          onOpenChange={(o) => !o && setClosing(null)}
          title={t("admin.modules.close.title", { name: tx(closing.label_key) })}
          footer={
            <>
              <Button variant="ghost" onClick={() => setClosing(null)}>
                {t("common.cancel")}
              </Button>
              <Button variant="danger" loading={saving !== null} onClick={() => void change(closing, false)}>
                {t("admin.modules.close.confirm")}
              </Button>
            </>
          }
        >
          <p className="text-sm">{t("admin.modules.close.body")}</p>
        </Dialog>
      )}
    </>
  );
}
