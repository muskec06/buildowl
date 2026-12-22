import { Camera, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { api, call } from "@/api/client";
import { useCursorList } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Button, DateInput, EmptyState, Field, ImageGrid, Input, Select, Skeleton, formatDateTime, PageTitle, cn } from "@/design";
import { useI18n } from "@/i18n";

import { PhotoDialog } from "./PhotoDialog";
import { NONE, fromSelect, photoSrc, useLocations, useWorkItems, type Photo } from "./parts";

type Filters = { date_from: string; date_to: string; location_id: string; work_item_id: string; tag: string };
const EMPTY: Filters = { date_from: "", date_to: "", location_id: NONE, work_item_id: NONE, tag: "" };

/** Site photos of the current project: filterable grid, large view, edit and delete. */
export function Gallery() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const locations = useLocations(current?.id);
  const workItems = useWorkItems(current?.id);
  const [filters, setFilters] = useState<Filters>(EMPTY);
  const [open, setOpen] = useState<Photo | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const query = {
    project_id: current?.id ?? "",
    date_from: filters.date_from || undefined,
    date_to: filters.date_to || undefined,
    location_id: fromSelect(filters.location_id) ?? undefined,
    work_item_id: fromSelect(filters.work_item_id) ?? undefined,
    tag: filters.tag.trim() || undefined,
  };
  const list = useCursorList(["site", "photos", query], (cursor) =>
    call(api.GET("/api/v1/site/photos", { params: { query: { ...query, cursor, limit: 60 } } })),
  );
  const set = (patch: Partial<Filters>) => setFilters((f) => ({ ...f, ...patch }));
  const filtered = JSON.stringify(filters) !== JSON.stringify(EMPTY);

  if (!current) return <EmptyState title={t("site.no_project")} />;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("site.photos.title")}</PageTitle>
        {can("site.photo.upload") && (
          <Button icon={<Camera className="size-4" aria-hidden />} onClick={() => navigate("/site/photos/upload")}>
            {t("site.photos.upload")}
          </Button>
        )}
      </div>
      <Button
        variant="secondary"
        className="md:hidden"
        aria-expanded={filtersOpen}
        icon={<SlidersHorizontal className="size-4" aria-hidden />}
        onClick={() => setFiltersOpen(!filtersOpen)}
      >
        {t("site.filters")}
      </Button>
      <div className={cn("grid-cols-2 gap-3 md:grid md:grid-cols-5", filtersOpen ? "grid" : "hidden")}>
        <Field label={t("site.filter.date_from")}>
          {(p) => <DateInput {...p} value={filters.date_from} onValueChange={(v, ok) => ok && set({ date_from: v })} />}
        </Field>
        <Field label={t("site.filter.date_to")}>
          {(p) => <DateInput {...p} value={filters.date_to} onValueChange={(v, ok) => ok && set({ date_to: v })} />}
        </Field>
        <Field label={t("site.field.location")}>
          {(p) => (
            <Select
              {...p}
              value={filters.location_id}
              onValueChange={(v) => set({ location_id: v })}
              options={[{ value: NONE, label: t("site.filter.all") }, ...locations.rows.map((l) => ({ value: l.id, label: `${l.code} ${l.name}` }))]}
            />
          )}
        </Field>
        <Field label={t("site.field.work_item")}>
          {(p) => (
            <Select
              {...p}
              value={filters.work_item_id}
              onValueChange={(v) => set({ work_item_id: v })}
              options={[{ value: NONE, label: t("site.filter.all") }, ...workItems.rows.map((w) => ({ value: w.id, label: `${w.code} ${w.name}` }))]}
            />
          )}
        </Field>
        <Field label={t("site.field.tag")}>
          {(p) => <Input {...p} value={filters.tag} onChange={(e) => set({ tag: e.target.value })} />}
        </Field>
      </div>
      {filtered && (
        <Button size="sm" variant="ghost" onClick={() => setFilters(EMPTY)}>
          {t("site.filter.clear")}
        </Button>
      )}
      {list.loading ? (
        <Skeleton className="h-40 w-full" />
      ) : list.error ? (
        <EmptyState title={t("list.error")} action={<Button variant="secondary" onClick={list.retry}>{t("list.retry")}</Button>} />
      ) : list.rows.length === 0 ? (
        <EmptyState title={t(filtered ? "site.photos.none_match" : "site.photos.empty")} />
      ) : (
        <ImageGrid
          label={t("site.photos.title")}
          onOpen={(id) => setOpen(list.rows.find((p) => p.id === id) ?? null)}
          items={list.rows.map((p) => ({
            id: p.id,
            src: photoSrc(p, true),
            alt: `${t("site.photo")} ${formatDateTime(p.taken_at, locale)}`,
            caption: (
              <>
                <span className="block">{formatDateTime(p.taken_at, locale)}</span>
                <span className="block truncate">{[locations.name(p.location_id), ...p.tags].filter(Boolean).join(" · ") || "—"}</span>
              </>
            ),
          }))}
        />
      )}
      {list.hasMore && (
        <div className="flex justify-center">
          <Button variant="secondary" loading={list.loadingMore} onClick={list.onLoadMore}>
            {t("list.more")}
          </Button>
        </div>
      )}
      {open && <PhotoDialog photo={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
