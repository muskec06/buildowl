import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Camera, CheckCircle2, Pencil, RotateCcw, Wrench } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, idempotencyKey } from "@/api/client";
import { offlineQueue } from "@/app/offline/queue";
import { useParties } from "@/app/reference";
import { Badge, Button, Card, DateText, EmptyState, Field, FileButton, ImageGrid, Skeleton, Textarea, formatDateTime, useToast, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { PhotoDialog } from "./PhotoDialog";
import { photoSrc, uploadPhoto, useLocations, useWorkItems, type Photo } from "./parts";
import { PUNCH_TONE, usePunch, type PunchDetail as Detail, type PunchStatus } from "./punch";

const ICON: Record<string, ReactNode> = {
  resolved: <Wrench className="size-4" aria-hidden />,
  closed: <CheckCircle2 className="size-4" aria-hidden />,
  open: <RotateCcw className="size-4" aria-hidden />,
};

/** One punch item: details, photos of the defect and the fix, status steps and history. */
export function PunchDetail() {
  const { id = "" } = useParams();
  const { t, tx, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const detail = usePunch(id);
  const parties = useParties();
  const locations = useLocations(detail.data?.item.project_id);
  const workItems = useWorkItems(detail.data?.item.project_id);
  const [note, setNote] = useState("");
  const [added, setAdded] = useState<Photo[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Photo | null>(null);
  const key = useRef(idempotencyKey());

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
  const { item, photos, events } = detail.data;
  const refresh = () => client.invalidateQueries({ queryKey: ["site", "punch"] });

  async function addPhotos(files: File[]) {
    setBusy("photo");
    setError(null);
    try {
      for (const file of files) {
        const result = await uploadPhoto(
          file,
          { project_id: item.project_id, location_id: item.location_id, work_item_id: item.work_item_id, cost_code_id: null, tags: [], note: "" },
          idempotencyKey(),
        );
        if (result.state === "queued") toast({ tone: "warning", title: t("punch.photo.queued") });
        else setAdded((list) => (list.some((p) => p.id === result.photo.id) ? list : [...list, result.photo]));
      }
    } catch (e) {
      setError(tx(`error.${e instanceof ApiError ? e.code : "network"}`));
    } finally {
      setBusy(null);
    }
  }

  async function move(to: string) {
    setBusy(to);
    setError(null);
    try {
      const result = await offlineQueue.send({
        method: "POST",
        path: `/api/v1/site/punch/${item.id}/transition`,
        body: { kind: "json", value: { to, note: note.trim() || null, photo_ids: added.map((p) => p.id) } },
        key: key.current,
        label: `${item.code} → ${t(`punch.status.${to as PunchStatus}`)}`,
        invalidate: [["site", "punch"]],
      });
      key.current = idempotencyKey();
      setNote("");
      setAdded([]);
      if (result.state === "queued") toast({ tone: "brand", title: t("punch.queued") });
      else client.setQueryData(["site", "punch", "item", id], result.data as Detail);
      await refresh();
    } catch (e) {
      setError(tx(`error.${e instanceof ApiError ? e.code : "network"}`));
    } finally {
      setBusy(null);
    }
  }

  const field = (label: string, value: ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );
  const moveLabel = (to: string) => t(to === "open" ? (item.status === "closed" ? "punch.action.reopen" : "punch.action.send_back") : to === "resolved" ? "punch.action.resolve" : "punch.action.close");
  const allPhotos = photos.map((p) => ({ ...p.photo, stage: p.stage }));

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4 sm:p-6">
      <Link to="/site/punch" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("punch.list.title")}
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <PageTitle>
            {item.code} · {item.title}
          </PageTitle>
          <div className="flex flex-wrap gap-2">
            <Badge tone={PUNCH_TONE[item.status]}>{t(`punch.status.${item.status as PunchStatus}`)}</Badge>
            {item.overdue && <Badge tone="danger">{t("punch.overdue")}</Badge>}
          </div>
        </div>
        {item.can_edit && (
          <Button variant="secondary" icon={<Pencil className="size-4" aria-hidden />} onClick={() => navigate(`/site/punch/${item.id}/edit`)}>
            {t("common.edit")}
          </Button>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {field(t("site.field.location"), locations.name(item.location_id) ?? "—")}
        {field(t("site.field.work_item"), workItems.name(item.work_item_id) ?? "—")}
        {field(t("punch.field.party"), item.party_name ?? parties.name(item.party_id) ?? "—")}
        {field(t("punch.field.due_date"), <DateText value={item.due_date ?? null} />)}
      </dl>
      {item.description && (
        <Card>
          <p className="text-sm whitespace-pre-line text-fg">{item.description}</p>
        </Card>
      )}

      <Card title={`${t("punch.field.photos")} (${photos.length})`}>
        {photos.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("punch.photo.none")}</p>
        ) : (
          <ImageGrid
            label={t("punch.field.photos")}
            onOpen={(pid) => setOpen(allPhotos.find((p) => p.id === pid) ?? null)}
            items={allPhotos.map((p) => ({
              id: p.id,
              src: photoSrc(p, true),
              alt: `${t("site.photo")} ${formatDateTime(p.taken_at, locale)}`,
              caption: (
                <>
                  <span className="block font-medium">{t(`punch.stage.${p.stage as PunchStatus}`)}</span>
                  <span className="block">{formatDateTime(p.taken_at, locale)}</span>
                </>
              ),
            }))}
          />
        )}
      </Card>

      {item.transitions.length > 0 && (
        <Card title={t("punch.actions")}>
          <div className="space-y-3">
            <Field label={t("punch.field.note")} optional={t("common.optional")}>
              {(p) => <Textarea {...p} rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />}
            </Field>
            <div className="flex flex-wrap items-center gap-2">
              <FileButton size="sm" variant="secondary" accept="image/*" capture="environment" loading={busy === "photo"} icon={<Camera className="size-4" aria-hidden />} onFiles={(files) => void addPhotos(files)}>
                {t("punch.photo.take")}
              </FileButton>
              {added.length > 0 && <span className="text-sm text-fg-muted">{t("punch.photo.added", { count: added.length })}</span>}
            </div>
            <div className="flex flex-wrap gap-2">
              {item.transitions.map((to) => (
                <Button key={to} variant={to === "open" || (to === "closed" && item.transitions.includes("resolved")) ? "secondary" : "primary"} icon={ICON[to]} loading={busy === to} disabled={busy !== null} onClick={() => void move(to)}>
                  {moveLabel(to)}
                </Button>
              ))}
            </div>
            {error && (
              <p role="alert" className="text-sm text-danger">
                {error}
              </p>
            )}
          </div>
        </Card>
      )}

      <Card title={t("punch.history")}>
        <ol aria-label={t("punch.history")} className="space-y-2">
          {events.map((e, i) => (
            <li key={i} className="text-sm">
              <span className="font-medium text-fg">{e.from_status ? `${t(`punch.status.${e.from_status as PunchStatus}`)} → ` : ""}{t(`punch.status.${e.to_status as PunchStatus}`)}</span>
              <span className="text-fg-muted"> · {e.actor_name ?? "—"} · {formatDateTime(e.at, locale)}</span>
              {e.note && <span className="block text-fg">{e.note}</span>}
            </li>
          ))}
        </ol>
      </Card>
      {open && <PhotoDialog photo={open} onClose={() => { setOpen(null); void refresh(); }} />}
    </div>
  );
}
