import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardX, Save, Trash2 } from "lucide-react";
import { useRef, useState } from "react";
import { useNavigate } from "react-router";

import { ApiError, api, call, idempotencyKey } from "@/api/client";
import { useProject } from "@/app/project";
import { useCostCodes } from "@/app/reference";
import { Button, Dialog, Field, ImageView, Input, Select, Textarea, formatDateTime, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { NONE, fromSelect, parseTags, photoSrc, useLocations, useWorkItems, type Photo } from "./parts";

/** Large view of one photo with its details; the uploader (or a manager) edits or deletes it. */
export function PhotoDialog({ photo, onClose }: { photo: Photo; onClose: () => void }) {
  const { t, tx, locale } = useI18n();
  const client = useQueryClient();
  const toast = useToast();
  const locations = useLocations(photo.project_id);
  const workItems = useWorkItems(photo.project_id);
  const costCodes = useCostCodes();
  const navigate = useNavigate();
  const { can } = useProject();
  const punch = can("site.punch.write");
  const [draft, setDraft] = useState({
    location_id: photo.location_id ?? NONE,
    work_item_id: photo.work_item_id ?? NONE,
    cost_code_id: photo.cost_code_id ?? NONE,
    tags: photo.tags.join(", "),
    note: photo.note ?? "",
  });
  const [confirming, setConfirming] = useState(false);
  const key = useRef(idempotencyKey());
  const done = () => void client.invalidateQueries({ queryKey: ["site", "photos"] });

  const save = useMutation({
    mutationFn: () =>
      call(
        api.PATCH("/api/v1/site/photos/{photo_id}", {
          params: { path: { photo_id: photo.id } },
          body: {
            location_id: fromSelect(draft.location_id),
            work_item_id: fromSelect(draft.work_item_id),
            cost_code_id: fromSelect(draft.cost_code_id),
            tags: parseTags(draft.tags),
            note: draft.note.trim() || null,
          },
          headers: { "Idempotency-Key": key.current },
        }),
      ),
    onSuccess: () => {
      key.current = idempotencyKey();
      toast({ tone: "success", title: t("site.photo.saved") });
      done();
      onClose();
    },
  });
  const remove = useMutation({
    mutationFn: () => call(api.DELETE("/api/v1/site/photos/{photo_id}", { params: { path: { photo_id: photo.id } } })),
    onSuccess: () => {
      toast({ tone: "success", title: t("site.photo.deleted") });
      done();
      onClose();
    },
  });
  const error = save.error ?? remove.error;
  const src = photoSrc(photo, false);
  const options = (rows: { id: string; code: string; name: string }[]) => [
    { value: NONE, label: "—" },
    ...rows.map((r) => ({ value: r.id, label: `${r.code} ${r.name}` })),
  ];
  const edit = photo.can_edit;

  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={formatDateTime(photo.taken_at, locale)}
      description={[photo.uploader_name, photo.filename].filter(Boolean).join(" · ")}
      footer={
        (edit || punch) && (
          <>
            {punch && (
              <Button variant="secondary" icon={<ClipboardX className="size-4" aria-hidden />} onClick={() => navigate(`/site/punch/new?photo=${photo.id}`)}>
                {t("punch.from_photo")}
              </Button>
            )}
            {edit && (confirming ? (
              <Button variant="danger" loading={remove.isPending} onClick={() => remove.mutate()}>
                {t("site.photo.delete_confirm")}
              </Button>
            ) : (
              <Button variant="ghost" icon={<Trash2 className="size-4" aria-hidden />} onClick={() => setConfirming(true)}>
                {t("common.delete")}
              </Button>
            ))}
            {edit && (
              <Button icon={<Save className="size-4" aria-hidden />} loading={save.isPending} onClick={() => save.mutate()}>
                {t("common.save")}
              </Button>
            )}
          </>
        )
      }
    >
      <div className="space-y-3">
        {src && (
          <a href={src} target="_blank" rel="noreferrer">
            <ImageView src={src} alt={`${t("site.photo")} ${formatDateTime(photo.taken_at, locale)}`} />
          </a>
        )}
        {edit ? (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("site.field.location")}>
              {(p) => <Select {...p} value={draft.location_id} onValueChange={(v) => setDraft({ ...draft, location_id: v })} options={options(locations.rows)} />}
            </Field>
            <Field label={t("site.field.work_item")}>
              {(p) => <Select {...p} value={draft.work_item_id} onValueChange={(v) => setDraft({ ...draft, work_item_id: v })} options={options(workItems.rows)} />}
            </Field>
            <Field label={t("site.field.cost_code")}>
              {(p) => <Select {...p} value={draft.cost_code_id} onValueChange={(v) => setDraft({ ...draft, cost_code_id: v })} options={options(costCodes.codes)} />}
            </Field>
            <Field label={t("site.field.tags")} hint={t("site.field.tags_hint")}>
              {(p) => <Input {...p} value={draft.tags} onChange={(e) => setDraft({ ...draft, tags: e.target.value })} />}
            </Field>
            <div className="sm:col-span-2">
              <Field label={t("site.field.note")}>
                {(p) => <Textarea {...p} maxLength={500} value={draft.note} onChange={(e) => setDraft({ ...draft, note: e.target.value })} />}
              </Field>
            </div>
          </div>
        ) : (
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            <dt className="text-fg-muted">{t("site.field.location")}</dt>
            <dd>{locations.name(photo.location_id) ?? "—"}</dd>
            <dt className="text-fg-muted">{t("site.field.work_item")}</dt>
            <dd>{workItems.name(photo.work_item_id) ?? "—"}</dd>
            <dt className="text-fg-muted">{t("site.field.cost_code")}</dt>
            <dd>{costCodes.name(photo.cost_code_id) ?? "—"}</dd>
            <dt className="text-fg-muted">{t("site.field.tags")}</dt>
            <dd>{photo.tags.join(", ") || "—"}</dd>
            <dt className="text-fg-muted">{t("site.field.note")}</dt>
            <dd>{photo.note ?? "—"}</dd>
          </dl>
        )}
        {error && (
          <p role="alert" className="text-sm text-danger">
            {tx(`error.${error instanceof ApiError ? error.code : "network"}`)}
          </p>
        )}
      </div>
    </Dialog>
  );
}
