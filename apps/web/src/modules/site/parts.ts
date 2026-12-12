import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api, call, type Schemas } from "@/api/client";

export type Photo = Schemas["PhotoOut"];
/** Select value for "no choice" (Radix Select has no empty value). */
export const NONE = "__none__";
/** Longest side the client sends (D-117: the client shrinks, the server makes the preview). */
export const MAX_SIDE = 2048;

export const fromSelect = (value: string) => (value === NONE ? null : value);

function useProjectList<T extends { id: string; code: string; name: string }>(
  kind: "locations" | "work-items",
  projectId: string | undefined,
  fetch: (id: string) => Promise<T[]>,
) {
  const query = useQuery({
    queryKey: ["reference", kind, projectId],
    queryFn: () => fetch(projectId!),
    enabled: Boolean(projectId),
    staleTime: 5 * 60_000,
  });
  const byId = useMemo(() => new Map((query.data ?? []).map((r) => [r.id, r])), [query.data]);
  return {
    rows: query.data ?? [],
    name: (id: string | null | undefined) => {
      const row = id ? byId.get(id) : undefined;
      return row ? `${row.code} ${row.name}` : undefined;
    },
  };
}

/** Places (block / floor / flat) of a project, for pickers and labels. */
export function useLocations(projectId: string | undefined) {
  return useProjectList("locations", projectId, (id) =>
    call(api.GET("/api/v1/projects/{project_id}/locations", { params: { path: { project_id: id } } })),
  );
}

/** Work items of a project, for pickers and labels. */
export function useWorkItems(projectId: string | undefined) {
  return useProjectList("work-items", projectId, (id) =>
    call(api.GET("/api/v1/projects/{project_id}/work-items", { params: { path: { project_id: id } } })),
  );
}

export function photoSrc(photo: Photo, thumbnail: boolean): string | null {
  if (!photo.attachment_id) return null;
  if (thumbnail && !photo.has_thumbnail) return null;
  return `/api/v1/files/${photo.attachment_id}/${thumbnail ? "thumbnail" : "content"}`;
}

/** "beton, Kalıp ,  " → ["beton", "Kalıp"]; the server normalizes case and duplicates. */
export function parseTags(text: string): string[] {
  return text
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
}

/**
 * Shrink a photo to MAX_SIDE (JPEG) before upload, so a phone on a site connection sends
 * ~0.5 MB instead of 5 MB. Small JPEGs go as they are (their EXIF capture time survives);
 * where the browser cannot decode (tests, old devices) the original is sent.
 */
export async function shrinkImage(file: File): Promise<Blob> {
  if (typeof createImageBitmap !== "function" || typeof document === "undefined") return file;
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    return file;
  }
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  if (scale === 1 && file.type === "image/jpeg") {
    bitmap.close();
    return file;
  }
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
  return blob ?? file;
}

/** Upload one photo; a fresh Idempotency-Key per file makes a retry safe. */
export async function uploadPhoto(
  file: File,
  meta: {
    project_id: string;
    location_id: string | null;
    work_item_id: string | null;
    cost_code_id: string | null;
    tags: string[];
    note: string;
  },
  key: string,
): Promise<{ photo: Photo; created: boolean }> {
  const blob = await shrinkImage(file);
  const form = new FormData();
  const name = blob === file ? file.name : `${file.name.replace(/\.[^.]+$/, "") || "photo"}.jpg`;
  form.append("file", blob, name);
  form.append("project_id", meta.project_id);
  form.append("taken_at", new Date(file.lastModified || Date.now()).toISOString());
  if (meta.location_id) form.append("location_id", meta.location_id);
  if (meta.work_item_id) form.append("work_item_id", meta.work_item_id);
  if (meta.cost_code_id) form.append("cost_code_id", meta.cost_code_id);
  for (const tag of meta.tags) form.append("tags", tag);
  if (meta.note.trim()) form.append("note", meta.note.trim());
  const { data, error, response } = await api.POST("/api/v1/site/photos", {
    body: form as never,
    bodySerializer: (b: unknown) => b as FormData,
    headers: { "Idempotency-Key": key },
  });
  const photo = await call(Promise.resolve({ data, error, response }));
  return { photo, created: response.status === 201 };
}
