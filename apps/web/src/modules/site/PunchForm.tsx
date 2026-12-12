import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Camera, Save, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { z } from "zod";

import { api, call, idempotencyKey } from "@/api/client";
import { useForm } from "@/app/form/useForm";
import { offlineQueue } from "@/app/offline/queue";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Card, DateInput, EmptyState, Field, FileButton, ImageGrid, Input, Select, Skeleton, Textarea, formatDateTime, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { NONE, fromSelect, photoSrc, uploadPhoto, useLocations, useWorkItems, type Photo } from "./parts";
import { usePunch, type PunchDetail } from "./punch";

const schema = z.object({
  title: z.string().trim().min(1, "form.required").max(200, "form.too_long"),
  description: z.string().max(4000, "form.too_long"),
  location_id: z.string(),
  work_item_id: z.string(),
  party_id: z.string(),
  due_date: z.string(),
});

function FormBody({ detail, initialPhoto }: { detail?: PunchDetail; initialPhoto?: Photo }) {
  const { t, tx, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const { current } = useProject();
  const item = detail?.item;
  const projectId = item?.project_id ?? current?.id;
  const parties = useParties();
  const locations = useLocations(projectId);
  const workItems = useWorkItems(projectId);
  const form = useForm(
    schema,
    {
      title: item?.title ?? "",
      description: item?.description ?? "",
      location_id: item?.location_id ?? initialPhoto?.location_id ?? NONE,
      work_item_id: item?.work_item_id ?? initialPhoto?.work_item_id ?? NONE,
      party_id: item?.party_id ?? NONE,
      due_date: item?.due_date ?? "",
    },
    { readOnly: Boolean(item && !item.can_edit) },
  );
  const [photos, setPhotos] = useState<Photo[]>(initialPhoto ? [initialPhoto] : []);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const err = (name: string) => (form.errors[name] ? tx(form.errors[name]) : undefined);
  const v = form.values;

  async function addPhotos(files: File[]) {
    if (!projectId) return;
    setUploading(true);
    try {
      for (const file of files) {
        const result = await uploadPhoto(
          file,
          { project_id: projectId, location_id: fromSelect(v.location_id), work_item_id: fromSelect(v.work_item_id), cost_code_id: null, tags: [], note: "" },
          idempotencyKey(),
        );
        if (result.state === "queued") toast({ tone: "warning", title: t("punch.photo.queued") });
        else setPhotos((list) => (list.some((p) => p.id === result.photo.id) ? list : [...list, result.photo]));
      }
    } catch (error) {
      form.applyError(error);
    } finally {
      setUploading(false);
    }
  }

  async function save() {
    const values = form.validate();
    if (!values || form.readOnly) return;
    const body = {
      title: values.title.trim(),
      description: values.description.trim() || null,
      location_id: fromSelect(values.location_id),
      work_item_id: fromSelect(values.work_item_id),
      party_id: fromSelect(values.party_id),
      due_date: values.due_date || null,
    };
    setSaving(true);
    try {
      // Through the offline queue: on site without connection the item waits on the phone.
      const result = await offlineQueue.send(
        item
          ? { method: "PATCH", path: `/api/v1/site/punch/${item.id}`, body: { kind: "json", value: body }, key: form.writeKey(), label: `${item.code} ${body.title}`, invalidate: [["site", "punch"]] }
          : { method: "POST", path: "/api/v1/site/punch", body: { kind: "json", value: { ...body, project_id: projectId, photo_ids: photos.map((p) => p.id) } }, key: form.writeKey(), label: `${t("punch.doc")} ${body.title}`, invalidate: [["site", "punch"]] },
      );
      form.succeeded();
      await client.invalidateQueries({ queryKey: ["site", "punch"] });
      if (result.state === "queued") {
        toast({ tone: "brand", title: t("punch.queued") });
        navigate("/site/punch");
        return;
      }
      navigate(`/site/punch/${(result.data as PunchDetail).item.id}`);
    } catch (error) {
      form.applyError(error);
    } finally {
      setSaving(false);
    }
  }

  const disabled = form.readOnly;
  const options = (rows: { id: string; code: string; name: string }[]) => [{ value: NONE, label: "—" }, ...rows.map((r) => ({ value: r.id, label: `${r.code} ${r.name}` }))];
  return (
    <form noValidate className="space-y-4" onSubmit={(e) => { e.preventDefault(); void save(); }}>
      {disabled && <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">{t("form.readonly")}</p>}
      {!item && (
        <Card
          title={t("punch.field.photos")}
          actions={
            <FileButton size="sm" variant="secondary" accept="image/*" capture="environment" loading={uploading} icon={<Camera className="size-4" aria-hidden />} onFiles={(files) => void addPhotos(files)}>
              {t("punch.photo.take")}
            </FileButton>
          }
        >
          {photos.length === 0 ? (
            <p className="text-sm text-fg-muted">{t("punch.photo.none")}</p>
          ) : (
            <div className="space-y-2">
              <ImageGrid
                label={t("punch.field.photos")}
                items={photos.map((p) => ({ id: p.id, src: photoSrc(p, true), alt: `${t("site.photo")} ${formatDateTime(p.taken_at, locale)}`, caption: formatDateTime(p.taken_at, locale) }))}
              />
              <div className="flex flex-wrap gap-2">
                {photos.map((p, i) => (
                  <Button key={p.id} type="button" size="sm" variant="ghost" icon={<X className="size-4" aria-hidden />} onClick={() => setPhotos(photos.filter((x) => x.id !== p.id))}>
                    {`${t("punch.photo.remove")} ${i + 1}`}
                  </Button>
                ))}
              </div>
            </div>
          )}
        </Card>
      )}
      <Card>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field label={t("punch.field.title")} error={err("title")}>
              {(p) => <Input {...p} maxLength={200} value={v.title} disabled={disabled} onChange={(e) => form.set("title", e.target.value)} />}
            </Field>
          </div>
          <Field label={t("site.field.location")} optional={t("common.optional")}>
            {(p) => <Select {...p} value={v.location_id} disabled={disabled} onValueChange={(x) => form.set("location_id", x)} options={options(locations.rows)} />}
          </Field>
          <Field label={t("site.field.work_item")} optional={t("common.optional")}>
            {(p) => <Select {...p} value={v.work_item_id} disabled={disabled} onValueChange={(x) => form.set("work_item_id", x)} options={options(workItems.rows)} />}
          </Field>
          <Field label={t("punch.field.party")} optional={t("common.optional")}>
            {(p) => (
              <Select {...p} value={v.party_id} disabled={disabled} onValueChange={(x) => form.set("party_id", x)} options={[{ value: NONE, label: "—" }, ...parties.parties.map((x) => ({ value: x.id, label: x.name }))]} />
            )}
          </Field>
          <Field label={t("punch.field.due_date")} optional={t("common.optional")}>
            {(p) => <DateInput {...p} value={v.due_date} disabled={disabled} onValueChange={(d, ok) => form.set("due_date", d, ok)} />}
          </Field>
          <div className="sm:col-span-2">
            <Field label={t("punch.field.description")} error={err("description")} optional={t("common.optional")}>
              {(p) => <Textarea {...p} rows={3} maxLength={4000} value={v.description} disabled={disabled} onChange={(e) => form.set("description", e.target.value)} />}
            </Field>
          </div>
        </div>
      </Card>
      {form.formError && (
        <p role="alert" className="text-sm text-danger">
          {tx(form.formError)}
        </p>
      )}
      <div className="flex gap-2">
        <Button type="submit" icon={<Save className="size-4" aria-hidden />} loading={saving} disabled={disabled || uploading || !projectId}>
          {t("common.save")}
        </Button>
        <Button type="button" variant="ghost" onClick={() => navigate(item ? `/site/punch/${item.id}` : "/site/punch")}>
          {t("common.cancel")}
        </Button>
      </div>
    </form>
  );
}

function Page({ title, back, children }: { title: string; back: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <Link to={back} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("punch.list.title")}
      </Link>
      <h1 className="text-xl font-semibold text-fg">{title}</h1>
      {children}
    </div>
  );
}

/** /site/punch/new[?photo=<id>] — quick entry on the phone, optionally from a photo. */
export function NewPunch() {
  const { t } = useI18n();
  const [search] = useSearchParams();
  const photoId = search.get("photo");
  const photo = useQuery({
    queryKey: ["site", "photos", "one", photoId],
    queryFn: () => call(api.GET("/api/v1/site/photos/{photo_id}", { params: { path: { photo_id: photoId! } } })),
    enabled: Boolean(photoId),
    retry: false,
  });
  return (
    <Page title={t("punch.form.title.create")} back="/site/punch">
      {photoId && photo.isPending ? <Skeleton className="h-64 w-full" /> : <FormBody initialPhoto={photo.data} />}
    </Page>
  );
}

/** /site/punch/:id/edit */
export function PunchEdit() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const detail = usePunch(id);
  return (
    <Page title={t("punch.form.title.edit")} back={`/site/punch/${id}`}>
      {detail.error ? <EmptyState title={t("error.not_found")} /> : !detail.data ? <Skeleton className="h-64 w-full" /> : <FormBody key={detail.data.item.id} detail={detail.data} />}
    </Page>
  );
}
