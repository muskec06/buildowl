

### 03a-gunluk-rapor-api — tamam (86f5f00)
- Ne var: site `DailyReport`, `DailyCrew`, `DailyEquipment` (göç 0022); belge `site.daily_report` (GNR); service `create_report`, `update_report`, `submit_report`, `get_report`, `list_reports`, `previous_report`, `report_photos`; hata `report_exists`, `temp_order`; ara rapor docs/reports/2026-12-12-faz-8-ara.md
- Sonraki adımın kullanacağı: `POST/GET /api/v1/site/reports` (liste: project_id, date_from, date_to, status), `GET/PATCH /site/reports/{id}` (`DailyReportDetailOut`: report, document, crew, equipment, photos), `POST /site/reports/{id}/submit`, `GET /site/reports/previous?project_id=&before=` (şablon; yoksa null)
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_daily_report.py
- Karar: D-120
- Açık/sorun: tek canlı rapor kuralı DB kısıtı değil, servis kontrolü; menü 03b'de
