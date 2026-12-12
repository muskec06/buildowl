# Faz 8 — Site + mobil: eski devir notları

### 01a-fotograf-api — tamam (4b3765c)
- Ne var: modül `site` (izinler `site.read`, `site.photo.upload`, `site.photo.manage`); `SitePhoto` (göç 0021; `source_sha256` ile tekrar yükleme aynı kaydı döner); service `upload_photo`, `list_photos`, `get_photo`, `update_photo`, `delete_photo`, `photo_owner`; core: `filetypes.stamp_jpeg`/`image_taken_at`, `Attachable.managed` + `files.delete(by_owner=)`, çok parçalı formda `Idempotency-Key`
- Sonraki adımın kullanacağı: `POST /api/v1/site/photos` (multipart `file` + `project_id`, `taken_at`, `location_id`, `work_item_id`, `cost_code_id`, `tags` (tekrarlı), `note`; 201 yeni / 200 mevcut), `GET /site/photos?project_id=&date_from=&date_to=&location_id=&work_item_id=&cost_code_id=&tag=&cursor=`, `GET/PATCH/DELETE /site/photos/{id}` (`PhotoOut.can_edit`); görüntü `/api/v1/files/{attachment_id}/content|thumbnail`
- Çalıştır: uv run pytest -q buildowl/modules/site
- Karar: D-117
- Açık/sorun: konum süzgeci alt konumları kapsamıyor (tam eşleşme); istemci küçültmesi 01b'de
