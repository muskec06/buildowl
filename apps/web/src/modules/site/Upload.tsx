import { ArrowLeft, Camera, CheckCircle2, CloudUpload, Images, Loader2, XCircle } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";

import { ApiError, idempotencyKey } from "@/api/client";
import { useQueueEvents } from "@/app/offline/hooks";
import { useProject } from "@/app/project";
import { useCostCodes } from "@/app/reference";
import { Button, Card, EmptyState, Field, FileButton, Input, Select, Textarea } from "@/design";
import { useI18n } from "@/i18n";

import { NONE, fromSelect, parseTags, uploadPhoto, useLocations, useWorkItems } from "./parts";

type Item = {
  id: string;
  name: string;
  file: File;
  key: string;
  state: "waiting" | "sending" | "queued" | "done" | "duplicate" | "failed";
  error?: string;
  /** Offline queue entry while the photo waits for the connection. */
  entryId?: string;
};

/**
 * Phone-first upload: take a picture or choose several; each goes up at once with the place,
 * work item, cost code, tags and note chosen above (one Idempotency-Key per file).
 */
export function Upload() {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { current, can } = useProject();
  const locations = useLocations(current?.id);
  const workItems = useWorkItems(current?.id);
  const costCodes = useCostCodes();
  const [meta, setMeta] = useState({ location_id: NONE, work_item_id: NONE, cost_code_id: NONE, tags: "", note: "" });
  const [items, setItems] = useState<Item[]>([]);
  // A queued photo that got through later (still on this screen).
  useQueueEvents((event) => {
    if (event.type !== "sent") return;
    setItems((list) =>
      list.map((i) => (i.entryId === event.entry.id ? { ...i, state: event.status === 201 ? "done" : "duplicate" } : i)),
    );
  });

  if (!current) return <EmptyState title={t("site.no_project")} />;
  if (!can("site.photo.upload")) return <EmptyState title={t("site.upload.forbidden")} />;
  const projectId = current.id;

  const update = (id: string, patch: Partial<Item>) =>
    setItems((list) => list.map((i) => (i.id === id ? { ...i, ...patch } : i)));

  async function send(list: Item[]) {
    for (const item of list) {
      update(item.id, { state: "sending", error: undefined });
      try {
        const result = await uploadPhoto(
          item.file,
          {
            project_id: projectId,
            location_id: fromSelect(meta.location_id),
            work_item_id: fromSelect(meta.work_item_id),
            cost_code_id: fromSelect(meta.cost_code_id),
            tags: parseTags(meta.tags),
            note: meta.note,
          },
          item.key,
        );
        update(item.id, result.state === "queued" ? { state: "queued", entryId: result.entryId } : { state: result.state });
      } catch (e) {
        update(item.id, { state: "failed", error: e instanceof ApiError ? e.code : "network" });
      }
    }
    void client.invalidateQueries({ queryKey: ["site", "photos"] });
  }

  function add(files: File[]) {
    const added = files.map((file) => ({
      id: idempotencyKey(),
      key: idempotencyKey(),
      name: file.name,
      file,
      state: "waiting" as const,
    }));
    setItems((list) => [...added, ...list]);
    void send(added);
  }

  const options = (rows: { id: string; code: string; name: string }[]) => [
    { value: NONE, label: "—" },
    ...rows.map((r) => ({ value: r.id, label: `${r.code} ${r.name}` })),
  ];
  const busy = items.some((i) => i.state === "sending" || i.state === "waiting");
  const failed = items.filter((i) => i.state === "failed");

  return (
    <div className="mx-auto max-w-xl space-y-4 p-4 sm:p-6">
      <div className="flex items-center gap-2">
        <Button variant="ghost" size="sm" aria-label={t("site.upload.back")} icon={<ArrowLeft className="size-4" aria-hidden />} onClick={() => navigate("/site/photos")} />
        <h1 className="text-xl font-semibold text-fg">{t("site.upload.title")}</h1>
      </div>
      <Card>
        <div className="grid gap-3">
          <Field label={t("site.field.location")} optional={t("common.optional")}>
            {(p) => <Select {...p} value={meta.location_id} onValueChange={(v) => setMeta({ ...meta, location_id: v })} options={options(locations.rows)} />}
          </Field>
          <Field label={t("site.field.work_item")} optional={t("common.optional")}>
            {(p) => <Select {...p} value={meta.work_item_id} onValueChange={(v) => setMeta({ ...meta, work_item_id: v })} options={options(workItems.rows)} />}
          </Field>
          <Field label={t("site.field.cost_code")} optional={t("common.optional")}>
            {(p) => <Select {...p} value={meta.cost_code_id} onValueChange={(v) => setMeta({ ...meta, cost_code_id: v })} options={options(costCodes.codes)} />}
          </Field>
          <Field label={t("site.field.tags")} hint={t("site.field.tags_hint")} optional={t("common.optional")}>
            {(p) => <Input {...p} value={meta.tags} onChange={(e) => setMeta({ ...meta, tags: e.target.value })} />}
          </Field>
          <Field label={t("site.field.note")} optional={t("common.optional")}>
            {(p) => <Textarea {...p} maxLength={500} value={meta.note} onChange={(e) => setMeta({ ...meta, note: e.target.value })} />}
          </Field>
        </div>
      </Card>
      <div className="grid grid-cols-2 gap-2">
        <FileButton accept="image/*" capture="environment" onFiles={add} icon={<Camera className="size-4" aria-hidden />}>
          {t("site.upload.camera")}
        </FileButton>
        <FileButton variant="secondary" accept="image/jpeg,image/png,image/webp" multiple onFiles={add} icon={<Images className="size-4" aria-hidden />}>
          {t("site.upload.choose")}
        </FileButton>
      </div>
      {items.length > 0 && (
        <Card title={t("site.upload.queue")}>
          <ul aria-label={t("site.upload.queue")} className="space-y-1.5 text-sm">
            {items.map((i) => (
              <li key={i.id} className="flex items-center justify-between gap-2">
                <span className="truncate">{i.name}</span>
                <span className="flex shrink-0 items-center gap-1 text-xs text-fg-muted">
                  {i.state === "sending" || i.state === "waiting" ? (
                    <Loader2 className="size-4 animate-spin" aria-hidden />
                  ) : i.state === "queued" ? (
                    <CloudUpload className="size-4" aria-hidden />
                  ) : i.state === "failed" ? (
                    <XCircle className="size-4 text-danger" aria-hidden />
                  ) : (
                    <CheckCircle2 className="size-4 text-success" aria-hidden />
                  )}
                  {i.state === "failed" ? tx(`error.${i.error ?? "network"}`) : tx(`site.upload.state.${i.state}`)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex flex-wrap justify-end gap-2">
            {failed.length > 0 && !busy && (
              <Button variant="secondary" size="sm" onClick={() => void send(failed)}>
                {t("site.upload.retry")}
              </Button>
            )}
            <Button size="sm" disabled={busy} onClick={() => navigate("/site/photos")}>
              {t("site.upload.to_gallery")}
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
