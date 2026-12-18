# Apple Health ingestion

Place the original ZIP at `data/raw/subject_001/export.zip` and double-click **Import-Health.cmd** in the project root. The window stays open to show counts. No extraction or cloud service is required. Close any program holding the DuckDB file before starting.

## PowerShell from the project root

```powershell
.\.venv\Scripts\python.exe -m ingestion.apple_health_parser
.\.venv\Scripts\python.exe -m ingestion.apple_health_parser --subject subject_002 --input "D:\private\export.zip"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Use one stable anonymous ID per person. The optional input accepts an extracted XML file too. Run with --init to prepare folders and schema without importing.

## What the import does

The parser streams the single export.xml from the archive in batches. It scans all Record elements and keeps sleep stages, heart rate, resting heart rate, HRV SDNN, respiratory rate, sleeping wrist temperature and oxygen saturation. Original units are retained. Malformed selected readings and unknown stages count as invalid. A broken archive or malformed XML rolls back the import. The imports table logs successful runs.

The database at `data/sleep.duckdb` contains measurements, subjects, imports, an empty wake_feedback table and views for each metric. Reimporting a full export skips identical selected records by subject and stored fields. This is append-only. Edits may add versions and deletions in Health do not remove existing records. Time values retain original text and offsets alongside timestamp columns. Creation time does not establish when measurements became available to a watch app.

The sleep_sessions view groups by subject, source name and local noon-to-noon period using interval start. It merges overlapping sleep, includes unspecified sleep, excludes InBed and subtracts recorded awake time. Naps can be included. Review source names before analysis. The count of sleep dates is not a count of validated nights.

```sql
SELECT source_name, wake_date, round(asleep_minutes / 60, 2) AS hours
FROM sleep_sessions WHERE subject_id = 'subject_001'
ORDER BY wake_date DESC LIMIT 20;
```

Keep raw files and the database private. They are not encrypted by the importer. Source and device fields can identify people. Git ignore rules do not restrict local access or cloud backups.
