import tempfile
import unittest
import zipfile
from pathlib import Path

import duckdb
from lxml import etree
from ingestion.apple_health_parser import setup, ingest, SLEEP

def rec(kind, value, start="23:00", end="23:30"):
    return (f'<Record type="{kind}" value="{value}" sourceName="Watch" '
            f'startDate="2026-01-01 {start}:00 -0500" endDate="2026-01-01 {end}:00 -0500" '
            'creationDate="2026-01-02 08:00:00 -0500"/>')

def sleep(stage, start="23:00", end="23:30"):
    return rec(SLEEP, "HKCategoryValueSleepAnalysis"+stage, start, end)

HR = "HKQuantityTypeIdentifierHeartRate"
HEADER = '<?xml version="1.0"?><!DOCTYPE HealthData [<!ELEMENT HealthData ANY>]><HealthData>'

class ImportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "export.xml"
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        setup(self.db)

    def test_archive(self):
        path = self.file.with_suffix(".zip")
        text = (HEADER + sleep("InBed")+sleep("AsleepCore")+sleep("AsleepCore")+
                sleep("AsleepDeep","23:20","23:40")+sleep("Awake","23:10","23:15")+
                rec(HR,"55")+rec(HR,"bad")+rec("Other","9")+"</HealthData>")
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("apple_health_export/export.xml",text)
            archive.writestr("apple_health_export/export_cda.xml","ignored")
        self.assertEqual(ingest(self.db,"subject_001",path),
                         dict(scanned=8,inserted=5,duplicates=1,invalid=1))
        self.assertEqual(ingest(self.db,"subject_001",path)["inserted"],0)
        self.assertEqual(self.db.execute("SELECT asleep_minutes,wake_date::VARCHAR FROM sleep_sessions").fetchone(),
                         (35.0,"2026-01-02"))
        self.assertEqual(self.db.execute("SELECT reading,hour(start_at),hour(created_at) FROM heart_rate").fetchone(),(55,4,13))
        self.assertEqual(ingest(self.db,"subject_002",path)["inserted"],5)

    def test_failure_after_batch(self):
        self.file.write_text(HEADER+rec(HR,"70")*10001)
        with self.assertRaises(etree.XMLSyntaxError):
            ingest(self.db,"subject_001",self.file)
        self.assertEqual(self.db.execute("SELECT count(*) FROM measurements").fetchone()[0],0)

    def test_xml(self):
        self.file.write_text(HEADER+sleep("AsleepREM")+sleep("AsleepUnspecified")+"</HealthData>")
        self.assertEqual(ingest(self.db,"subject_001",self.file)["inserted"],2)
        self.assertEqual(self.db.execute("SELECT asleep_minutes FROM sleep_sessions").fetchone()[0],30)
