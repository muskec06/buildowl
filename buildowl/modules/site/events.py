"""Event names published by site (list them in MANIFEST.publishes)."""

# A daily report with progress entries was approved; payload: report_id, report_date,
# physical_percent (the project's physical progress % after it, as a string).
PROGRESS_RECORDED = "site.progress.recorded"
