import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { ContextPanel } from "@/app/ContextPanel";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useParties } from "@/app/reference";
import { Card, DateText, EmptyState, ImageGrid, PercentText, Skeleton, Table, Td, Th, Tr, formatDateTime, formatDecimal } from "@/design";
import { useI18n } from "@/i18n";

import { PhotoDialog } from "./PhotoDialog";
import { photoSrc, type Photo } from "./parts";
import { percentRatio } from "./progress";
import { useReport } from "./reports";

/** One day on site: the report document, crew, machines and the photos of that day. */
export function ReportDetail() {
  const { id = "" } = useParams();
  const { t, tx, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const parties = useParties();
  const detail = useReport(id);
  const [open, setOpen] = useState<Photo | null>(null);

  if (detail.error) {
    const missing = detail.error instanceof ApiError && detail.error.status === 404;
    return <EmptyState title={t(missing ? "error.not_found" : "list.error")} />;
  }
  if (!detail.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  const { report, document, crew, equipment, progress, photos } = detail.data;
  const field = (label: string, value: ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );
  const temps = [report.temp_min, report.temp_max].filter((x) => x !== null).map((x) => `${x} °C`).join(" / ");
  const text = (label: string, value: string | null) =>
    value ? (
      <div>
        <h3 className="text-xs text-fg-muted">{label}</h3>
        <p className="text-sm whitespace-pre-line text-fg">{value}</p>
      </div>
    ) : null;

  return (
    <div className="flex min-h-full">
      <div className="min-w-0 flex-1 space-y-4 p-4 sm:p-6">
        <Link to="/site/reports" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden />
          {t("report.list.title")}
        </Link>
        <DocumentHeader
          title={t("site.doc.daily_report")}
          document={document}
          amountless
          onChanged={() => void client.invalidateQueries({ queryKey: ["document-owner"] })}
          onEdit={() => navigate(`/site/reports/${id}/edit`)}
          onSubmit={(key) =>
            call(api.POST("/api/v1/site/reports/{report_id}/submit", { params: { path: { report_id: id } }, headers: { "Idempotency-Key": key } }))
          }
        />
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          {field(t("report.field.date"), <DateText value={report.report_date} />)}
          {field(t("report.field.weather"), report.weather ? tx(`report.weather.${report.weather}`) : "—")}
          {field(t("report.field.temperature"), temps || "—")}
          {field(t("report.field.headcount"), report.headcount)}
        </dl>
        {(report.work_done || report.obstacles || report.note) && (
          <Card>
            <div className="space-y-3">
              {text(t("report.field.work_done"), report.work_done)}
              {text(t("report.field.obstacles"), report.obstacles)}
              {text(t("site.field.note"), report.note)}
            </div>
          </Card>
        )}
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title={t("report.form.crew")}>
            {crew.length === 0 ? (
              <p className="text-sm text-fg-muted">—</p>
            ) : (
              <Table aria-label={t("report.form.crew")}>
                <thead>
                  <Tr>
                    <Th>{t("report.field.trade")}</Th>
                    <Th>{t("report.field.party")}</Th>
                    <Th numeric>{t("report.field.people")}</Th>
                  </Tr>
                </thead>
                <tbody>
                  {crew.map((c, i) => (
                    <Tr key={i}>
                      <Td>{c.trade}</Td>
                      <Td>{parties.name(c.party_id) ?? "—"}</Td>
                      <Td numeric>{c.headcount}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
          <Card title={t("report.form.equipment")}>
            {equipment.length === 0 ? (
              <p className="text-sm text-fg-muted">—</p>
            ) : (
              <Table aria-label={t("report.form.equipment")}>
                <thead>
                  <Tr>
                    <Th>{t("report.field.machine")}</Th>
                    <Th numeric>{t("report.field.quantity")}</Th>
                  </Tr>
                </thead>
                <tbody>
                  {equipment.map((e, i) => (
                    <Tr key={i}>
                      <Td>{e.name}</Td>
                      <Td numeric>{e.quantity}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </div>
        {progress.length > 0 && (
          <Card title={t("progress.title")}>
            <Table aria-label={t("progress.title")}>
              <thead>
                <Tr>
                  <Th>{t("progress.field.item")}</Th>
                  <Th numeric>{t("progress.field.state")}</Th>
                  <Th numeric>{t("progress.completion")}</Th>
                  <Th numeric>{t("progress.previous")}</Th>
                </Tr>
              </thead>
              <tbody>
                {progress.map((p) => (
                  <Tr key={p.work_item_id}>
                    <Td>
                      <span className="font-medium">{p.code}</span> {p.name}
                      {p.reason && <span className="block text-xs text-warning">{t("progress.field.reason")}: {p.reason}</span>}
                    </Td>
                    <Td numeric>
                      {p.quantity !== null ? `${formatDecimal(p.quantity, locale, 3)}${p.unit ? ` ${p.unit}` : ""}` : <PercentText value={percentRatio(p.percent ?? "0")} />}
                    </Td>
                    <Td numeric>
                      <span className={p.backwards ? "text-warning" : undefined}>
                        <PercentText value={percentRatio(p.completion)} />
                      </span>
                    </Td>
                    <Td numeric>{p.previous_percent !== null ? <PercentText value={percentRatio(p.previous_percent)} /> : "—"}</Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
          </Card>
        )}
        <Card title={`${t("report.photos")} (${photos.length})`}>
          {photos.length === 0 ? (
            <p className="text-sm text-fg-muted">{t("report.photos.none")}</p>
          ) : (
            <ImageGrid
              label={t("report.photos")}
              onOpen={(pid) => setOpen(photos.find((p) => p.id === pid) ?? null)}
              items={photos.map((p) => ({
                id: p.id,
                src: photoSrc(p, true),
                alt: `${t("site.photo")} ${formatDateTime(p.taken_at, locale)}`,
                caption: formatDateTime(p.taken_at, locale),
              }))}
            />
          )}
        </Card>
        {open && <PhotoDialog photo={open} onClose={() => { setOpen(null); void client.invalidateQueries({ queryKey: ["document-owner", "site-report", id] }); }} />}
      </div>
      <ContextPanel documentId={document.id} />
    </div>
  );
}
