import { CircleCheck, RefreshCw } from "lucide-react";

import { useSystemStatus } from "@/api/hooks";
import { Badge, Button, Card, DateText, EmptyState, Skeleton, Stat, Table, Td, Th, Tr, formatDecimal } from "@/design";
import { useI18n, type Locale } from "@/i18n";

/** Bytes as a short size (e.g. "1,2 GB"). */
function size(bytes: number | null, locale: Locale): string {
  if (bytes === null) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${formatDecimal(value.toFixed(1), locale, unit === 0 ? 0 : 1)} ${units[unit]}`;
}

/** Administrator view of the server checks (`buildowl ops-check`; D-129). */
export function SystemStatus() {
  const { t, tx, locale } = useI18n();
  const status = useSystemStatus();
  const s = status.data;
  const ok = (good: boolean) => <Badge tone={good ? "success" : "danger"}>{t(good ? "system.ok" : "system.down")}</Badge>;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold text-fg">{t("system.title")}</h1>
        <Button variant="secondary" size="sm" onClick={() => void status.refetch()} loading={status.isFetching}>
          <RefreshCw className="size-4" aria-hidden />
          {t("system.refresh")}
        </Button>
      </div>
      {!s ? (
        <Skeleton className="h-40 w-full" />
      ) : (
        <>
          <Card title={t("system.findings")}>
            {s.findings.length === 0 ? (
              <EmptyState icon={<CircleCheck className="size-8 text-success" aria-hidden />} title={t("system.findings.none")} />
            ) : (
              <ul className="space-y-2">
                {s.findings.map((f) => (
                  <li key={`${f.code}-${f.subject}`} className="flex flex-wrap items-center gap-2 text-sm text-fg">
                    <Badge tone={f.severity === "critical" ? "danger" : "warning"}>{tx(`system.severity.${f.severity}`)}</Badge>
                    <span>{tx(`system.code.${f.code}`)}</span>
                    {f.subject && <span className="text-fg-muted">{f.subject}</span>}
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label={t("system.backup")} value={s.backups_watched ? <DateText value={s.backup_at} /> : t("system.backup.unwatched")} />
            <Stat label={t("system.backup.size")} value={size(s.backup_bytes, locale)} />
            <Stat
              label={t("system.errors")}
              value={s.errors_24h ?? "—"}
              tone={s.errors_24h !== null && s.errors_24h > Number(s.thresholds.errors_max_24h) ? "warning" : undefined}
            />
            <Stat label={t("system.version")} value={s.version} />
          </dl>
          <Card title={t("system.details")}>
            <Table>
              <tbody>
                <Tr>
                  <Th>{t("system.database")}</Th>
                  <Td>{ok(s.database_ok)}</Td>
                </Tr>
                <Tr>
                  <Th>{t("system.storage")}</Th>
                  <Td>{ok(s.storage_ok)}</Td>
                </Tr>
                <Tr>
                  <Th>{t("system.migration")}</Th>
                  <Td>
                    {s.revision ?? "—"}
                    {s.head && s.revision !== s.head && <span className="text-fg-muted"> → {s.head}</span>}
                  </Td>
                </Tr>
                {Object.entries(s.disk_free_percent).map(([name, free]) => (
                  <Tr key={name}>
                    <Th>{t("system.disk", { name })}</Th>
                    <Td numeric>{t("system.percent", { value: formatDecimal(free, locale, 1) })}</Td>
                  </Tr>
                ))}
                <Tr>
                  <Th>{t("system.checked_at")}</Th>
                  <Td>
                    <DateText value={s.checked_at} />
                  </Td>
                </Tr>
              </tbody>
            </Table>
          </Card>
        </>
      )}
    </div>
  );
}
