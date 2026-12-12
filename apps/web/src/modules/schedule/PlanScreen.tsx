import { CalendarDays, FileUp, Pencil, Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { ApiError, api, call, idempotencyKey } from "@/api/client";
import { useProject } from "@/app/project";
import { Badge, Button, Card, DateText, Dialog, EmptyState, Gantt, Skeleton, Table, Td, Th, Tr, formatDate, formatDateTime, todayIso, useToast, type GanttScale } from "@/design";
import { useI18n } from "@/i18n";

import { ActivityDialog } from "./ActivityDialog";
import { CalendarDialog } from "./CalendarDialog";
import { CurveBlock, type CurveBasis } from "./curve";
import { ganttLinks, ganttRows, usePlan, useRefreshPlan, type Activity, type Plan } from "./schedule";

type Confirm = { kind: "move"; activity: Activity; start: string } | { kind: "baseline" } | { kind: "delete"; activity: Activity };

function Body({ projectId, plan }: { projectId: string; plan: Plan }) {
  const { t, tx, locale } = useI18n();
  const toast = useToast();
  const refresh = useRefreshPlan(projectId);
  const editable = plan.can_write;
  const navigate = useNavigate();
  const [scale, setScale] = useState<GanttScale>("week");
  const [basis, setBasis] = useState<CurveBasis>("week");
  const [selected, setSelected] = useState<string | null>(null);
  const [editing, setEditing] = useState<Activity | "new" | null>(null);
  const [calendar, setCalendar] = useState(false);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [busy, setBusy] = useState(false);
  const byId = new Map(plan.activities.map((a) => [a.id, a]));

  async function run() {
    if (!confirm) return;
    setBusy(true);
    try {
      const headers = { "Idempotency-Key": idempotencyKey() };
      if (confirm.kind === "move") {
        await call(api.PATCH("/api/v1/schedule/activities/{activity_id}", { params: { path: { activity_id: confirm.activity.id } }, body: { not_before: confirm.start }, headers }));
      } else if (confirm.kind === "delete") {
        await call(api.DELETE("/api/v1/schedule/activities/{activity_id}", { params: { path: { activity_id: confirm.activity.id } } }));
      } else {
        await call(api.POST("/api/v1/schedule/plan/baseline", { params: { query: { project_id: projectId } }, headers }));
      }
      await refresh();
      toast({ tone: "success", title: t(confirm.kind === "baseline" ? "schedule.baseline.saved" : confirm.kind === "delete" ? "schedule.deleted" : "schedule.saved") });
      setConfirm(null);
    } catch (error) {
      toast({ tone: "danger", title: tx(`error.${error instanceof ApiError ? error.code : "network"}`) });
    } finally {
      setBusy(false);
    }
  }

  const confirmText =
    confirm?.kind === "move"
      ? t("schedule.move.body", { code: confirm.activity.code, date: formatDate(confirm.start, locale) })
      : confirm?.kind === "delete"
        ? t("schedule.delete.body", { code: confirm.activity.code })
        : plan.baseline_saved_at
          ? t("schedule.baseline.overwrite", { at: formatDateTime(plan.baseline_saved_at, locale) })
          : t("schedule.baseline.body");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-sm text-fg-muted">
        <span>
          {t("schedule.field.start_date")}: {plan.start_date ? <DateText value={plan.start_date} /> : "—"}
        </span>
        <span>
          {t("schedule.finish")}: {plan.finish_date ? <DateText value={plan.finish_date} /> : "—"}
        </span>
        <span>
          {t("schedule.baseline")}: {plan.baseline_saved_at ? formatDateTime(plan.baseline_saved_at, locale) : t("schedule.baseline.none")}
        </span>
        {editable && (
          <span className="ml-auto flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" icon={<FileUp className="size-4" aria-hidden />} onClick={() => navigate("/schedule/import")}>
              {t("schedule.import.title")}
            </Button>
            <Button size="sm" variant="secondary" icon={<CalendarDays className="size-4" aria-hidden />} onClick={() => setCalendar(true)}>
              {t("schedule.calendar")}
            </Button>
            <Button size="sm" variant="secondary" icon={<Save className="size-4" aria-hidden />} disabled={plan.activities.length === 0} onClick={() => setConfirm({ kind: "baseline" })}>
              {t("schedule.baseline.save")}
            </Button>
            <Button size="sm" icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
              {t("schedule.activity.add")}
            </Button>
          </span>
        )}
      </div>

      {plan.activities.length === 0 ? (
        <EmptyState title={t("schedule.empty.title")} body={t(editable ? "schedule.empty.body" : "schedule.empty.readonly")} />
      ) : (
        <>
          <Gantt
            label={t("schedule.gantt")}
            rows={ganttRows(plan)}
            links={ganttLinks(plan)}
            scale={scale}
            onScaleChange={setScale}
            today={todayIso()}
            selectedId={selected}
            onSelect={setSelected}
            onOpen={editable ? (id) => setEditing(byId.get(id) ?? null) : undefined}
            onMove={editable ? (id, start) => { const a = byId.get(id); if (a) setConfirm({ kind: "move", activity: a, start }); } : undefined}
          />
          <Card
            title={t("schedule.curve.title")}
            actions={
              <span className="flex gap-1" role="group" aria-label={t("gantt.scale")}>
                {(["day", "week", "month"] as const).map((b) => (
                  <Button key={b} size="sm" variant={b === basis ? "primary" : "ghost"} aria-pressed={b === basis} onClick={() => setBasis(b)}>
                    {t(`gantt.scale.${b}`)}
                  </Button>
                ))}
              </span>
            }
          >
            <CurveBlock projectId={projectId} basis={basis} />
          </Card>
          <Card title={t("schedule.activities")}>
            <Table aria-label={t("schedule.activities")}>
              <thead>
                <Tr>
                  <Th>{t("schedule.field.code")}</Th>
                  <Th>{t("schedule.field.name")}</Th>
                  <Th numeric>{t("schedule.field.duration")}</Th>
                  <Th>{t("schedule.planned_start")}</Th>
                  <Th>{t("schedule.planned_finish")}</Th>
                  <Th numeric>{t("schedule.float")}</Th>
                  <Th>{t("schedule.predecessors")}</Th>
                  {editable && <Th>{t("structure.actions")}</Th>}
                </Tr>
              </thead>
              <tbody>
                {plan.activities.map((a) => (
                  <Tr key={a.id} aria-current={a.id === selected ? "true" : undefined}>
                    <Td>
                      <span className="font-medium">{a.code}</span>
                    </Td>
                    <Td>
                      <span className="flex items-center gap-2">
                        {a.name}
                        {a.critical && <Badge tone="danger">{t("gantt.critical")}</Badge>}
                      </span>
                    </Td>
                    <Td numeric>{a.duration}</Td>
                    <Td>{a.planned_start ? <DateText value={a.planned_start} /> : "—"}</Td>
                    <Td>{a.planned_finish ? <DateText value={a.planned_finish} /> : "—"}</Td>
                    <Td numeric>{a.total_float ?? "—"}</Td>
                    <Td>
                      {plan.dependencies
                        .filter((d) => d.successor_id === a.id)
                        .map((d) => byId.get(d.predecessor_id)?.code ?? "?")
                        .join(", ") || "—"}
                    </Td>
                    {editable && (
                      <Td>
                        <span className="flex gap-1">
                          <Button size="sm" variant="ghost" aria-label={`${t("common.edit")} — ${a.code}`} icon={<Pencil className="size-4" aria-hidden />} onClick={() => setEditing(a)} />
                          <Button size="sm" variant="ghost" aria-label={`${t("common.delete")} — ${a.code}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setConfirm({ kind: "delete", activity: a })} />
                        </span>
                      </Td>
                    )}
                  </Tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </>
      )}

      {editing && <ActivityDialog projectId={projectId} plan={plan} activity={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      {calendar && <CalendarDialog projectId={projectId} plan={plan} onClose={() => setCalendar(false)} />}
      {confirm && (
        <Dialog
          open
          onOpenChange={(o) => !o && setConfirm(null)}
          title={t(confirm.kind === "move" ? "schedule.move.title" : confirm.kind === "delete" ? "schedule.delete.title" : "schedule.baseline.save")}
          description={confirmText}
          footer={
            <>
              <Button variant="ghost" onClick={() => setConfirm(null)}>
                {t("common.cancel")}
              </Button>
              <Button variant={confirm.kind === "delete" ? "danger" : "primary"} loading={busy} onClick={() => void run()}>
                {t(confirm.kind === "delete" ? "common.delete" : "common.confirm")}
              </Button>
            </>
          }
        >
          {confirm.kind === "move" && <p className="text-sm text-fg-muted">{t("schedule.move.hint")}</p>}
        </Dialog>
      )}
    </div>
  );
}

/** /schedule — the current project's plan: Gantt, activity table, calendar and baseline. */
export function PlanScreen() {
  const { t } = useI18n();
  const { current } = useProject();
  const plan = usePlan(current?.id);
  if (!current) return <EmptyState title={t("shell.project.none")} />;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div>
        <h1 className="text-xl font-semibold text-fg">{t("schedule.title")}</h1>
        <p className="text-sm text-fg-muted">{t("schedule.intro")}</p>
      </div>
      {plan.isPending ? (
        <Skeleton className="h-64 w-full" />
      ) : plan.isError ? (
        <p className="text-sm text-danger">{t("list.error")}</p>
      ) : (
        <Body projectId={current.id} plan={plan.data} />
      )}
    </div>
  );
}
