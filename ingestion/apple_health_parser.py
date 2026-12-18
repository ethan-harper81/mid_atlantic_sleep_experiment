"""Stream Apple Health ZIP/XML files into a local DuckDB database."""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from contextlib import contextmanager
from pathlib import Path

import duckdb
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
SLEEP = "HKCategoryTypeIdentifierSleepAnalysis"
METRICS = {
    "HKQuantityTypeIdentifier" + key: value for key, value in {
        "HeartRate": "heart_rate",
        "HeartRateVariabilitySDNN": "heart_rate_variability",
        "RestingHeartRate": "resting_heart_rate",
        "RespiratoryRate": "respiratory_rate",
        "AppleSleepingWristTemperature": "wrist_temperature",
        "OxygenSaturation": "blood_oxygen",
    }.items()
}
STAGES = {"HKCategoryValueSleepAnalysis" + k: v for k, v in {
    "InBed": "InBed", "Awake": "Awake", "Asleep": "Unspecified",
    "AsleepUnspecified": "Unspecified", "AsleepCore": "Core",
    "AsleepREM": "REM", "AsleepDeep": "Deep",
}.items()}
DATE = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:\.\d+)? ?(?:[+-]\d\d:?\d\d|Z)")


def setup(db):
    db.execute("SET TimeZone='UTC'")
    db.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8-sig"))
    for metric in METRICS.values():
        db.execute(f"CREATE OR REPLACE VIEW {metric} AS SELECT * FROM measurements WHERE metric='{metric}'")


@contextmanager
def xml_stream(path):
    if path.suffix.lower() == ".xml":
        with path.open("rb") as stream:
            yield stream
    else:
        with zipfile.ZipFile(path) as archive:
            matches = [i for i in archive.infolist() if Path(i.filename).name.lower() == "export.xml"]
            if len(matches) != 1:
                raise ValueError("Expected exactly one export.xml in the ZIP.")
            with archive.open(matches[0]) as stream:
                yield stream


class Records:
    """lxml target callbacks avoid building a document tree or extracting any files."""
    def __init__(self, db, subject):
        self.db, self.subject = db, subject
        self.batch = []
        self.scanned = self.selected = self.valid = 0
        self.root = None

    def start(self, tag, attrs):
        if self.root is None:
            self.root = tag
            if tag != "HealthData":
                raise ValueError("Expected Apple HealthData XML.")
        if tag != "Record":
            return
        self.scanned += 1
        kind = attrs.get("type")
        if kind != SLEEP and kind not in METRICS:
            return
        self.selected += 1
        value = attrs.get("value", "")
        stage = STAGES.get(value) if kind == SLEEP else None
        if kind == SLEEP and not stage:
            return
        dates = [attrs.get(k, "") for k in ("startDate", "endDate", "creationDate")]
        if not all(DATE.fullmatch(d) for d in dates[:2]) or (dates[2] and not DATE.fullmatch(dates[2])):
            return
        row = [self.subject, METRICS.get(kind, "sleep_stages"), None if stage else value,
               attrs.get("unit"), stage, *dates, attrs.get("sourceName", ""),
               attrs.get("sourceVersion"), attrs.get("device")]
        digest = hashlib.sha256(json.dumps(row, ensure_ascii=False).encode()).hexdigest()
        self.batch.append([digest, *row])
        if len(self.batch) >= 10000:
            self.flush()

    def flush(self):
        if not self.batch:
            return
        fields = "rid sid metric val unit stage s e c src ver dev".split()
        columns = ", ".join(f"unnest(?::VARCHAR[]) AS {f}" for f in fields)
        self.db.execute(f"""
            CREATE OR REPLACE TEMP TABLE valid_batch AS
            WITH raw_data AS (SELECT {columns}), parsed AS (
              SELECT *,try_cast(val AS DOUBLE) AS reading,
              try_cast(replace(replace(s,' -','-'),' +','+') AS TIMESTAMPTZ) AS t0,try_cast(replace(replace(e,' -','-'),' +','+') AS TIMESTAMPTZ) AS t1,
              try_cast(replace(replace(c,' -','-'),' +','+') AS TIMESTAMPTZ) AS tc FROM raw_data
            )
            SELECT rid,sid,metric,reading,unit,stage,t0,t1,tc,s,e,c,src,ver,dev
            FROM parsed WHERE t1>=t0 AND (c='' OR tc IS NOT NULL) AND
            ((stage IS NOT NULL AND t1>t0) OR isfinite(reading))
        """, [list(col) for col in zip(*self.batch)])
        self.valid += self.db.execute("SELECT count(*) FROM valid_batch").fetchone()[0]
        self.db.execute("INSERT OR IGNORE INTO measurements SELECT * FROM valid_batch")
        self.batch.clear()

    def end(self, tag):
        pass

    def close(self):
        pass


def ingest(db, subject, path):
    if not re.fullmatch(r"subject_[0-9]+", subject):
        raise ValueError("Use an ID like subject_001.")
    target = Records(db, subject)
    parser = etree.XMLParser(target=target, resolve_entities=False, load_dtd=False,
                             no_network=True, recover=False, collect_ids=False)
    db.execute("BEGIN")
    try:
        before = db.execute("SELECT count(*) FROM measurements").fetchone()[0]
        db.execute("INSERT OR IGNORE INTO subjects VALUES (?)", [subject])
        with xml_stream(path) as stream:
            while chunk := stream.read(1024 * 1024):
                parser.feed(chunk)
            parser.close()
        target.flush()
        inserted = db.execute("SELECT count(*) FROM measurements").fetchone()[0] - before
        stats = dict(scanned=target.scanned, inserted=inserted,
                     duplicates=target.valid-inserted, invalid=target.selected-target.valid)
        db.execute("INSERT INTO imports(subject_id,scanned,inserted,duplicates,invalid) VALUES (?,?,?,?,?)",
                   [subject, *stats.values()])
        db.execute("COMMIT")
        return stats
    except BaseException:
        db.execute("ROLLBACK")
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--subject", default="subject_001")
    p.add_argument("--input", type=Path, help="Override default export.zip with ZIP or XML")
    p.add_argument("--init", action="store_true", help="Create folders and schema only")
    args = p.parse_args()
    if not re.fullmatch(r"subject_[0-9]+", args.subject):
        p.error("Use an ID like subject_001.")
    folder = ROOT / "data" / "raw" / args.subject
    folder.mkdir(parents=True, exist_ok=True)
    path = args.input or folder / "export.zip"
    if not args.init and not path.is_file():
        p.error(f"Place the export at {path} and run again.")
    with duckdb.connect(str(ROOT / "data" / "sleep.duckdb")) as db:
        setup(db)
        if args.init:
            print("Ready for", path)
            return
        print("Importing locally for", args.subject, flush=True)
        stats = ingest(db, args.subject, path)
        print("  ".join(f"{k}={v}" for k, v in stats.items()))
        for metric, count in db.execute(
                "SELECT metric,count(*) FROM measurements WHERE subject_id=? GROUP BY 1 ORDER BY 1",
                [args.subject]).fetchall():
            print(metric, count)
        print("Sleep dates:", db.execute(
            "SELECT count(DISTINCT wake_date) FROM sleep_sessions WHERE subject_id=?",
            [args.subject]).fetchone()[0])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile, etree.XMLSyntaxError, duckdb.Error) as exc:
        print(f"Import failed ({type(exc).__name__}). Check the export and database access.", file=sys.stderr)
        sys.exit(1)

