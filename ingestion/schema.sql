CREATE TABLE IF NOT EXISTS subjects(subject_id VARCHAR PRIMARY KEY);
CREATE TABLE IF NOT EXISTS measurements(
  record_id VARCHAR PRIMARY KEY, subject_id VARCHAR NOT NULL, metric VARCHAR NOT NULL,
  reading DOUBLE, unit VARCHAR, stage VARCHAR,
  start_at TIMESTAMPTZ NOT NULL, end_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ,
  start_raw VARCHAR, end_raw VARCHAR, creation_raw VARCHAR,
  source_name VARCHAR, source_version VARCHAR, device VARCHAR
);
CREATE TABLE IF NOT EXISTS imports(
  subject_id VARCHAR, imported_at TIMESTAMPTZ DEFAULT current_timestamp,
  scanned BIGINT, inserted BIGINT, duplicates BIGINT, invalid BIGINT
);
CREATE TABLE IF NOT EXISTS wake_feedback(
  subject_id VARCHAR, wake_date DATE, rested INTEGER, grogginess INTEGER,
  difficulty INTEGER, snoozes INTEGER, notes VARCHAR, PRIMARY KEY(subject_id,wake_date)
);
CREATE OR REPLACE VIEW sleep_stages AS
 SELECT *,epoch(end_at-start_at)/60 AS duration_minutes
 FROM measurements WHERE metric='sleep_stages';

-- Attribute an interval to the local noon-to-noon period in which it starts.
-- Integrate covered time once per source. Exclude explicit awake intervals.
CREATE OR REPLACE VIEW sleep_sessions AS
WITH samples AS (
 SELECT *, cast(try_cast(left(start_raw,19) AS TIMESTAMP) + INTERVAL '12 hours' AS DATE) AS wake_date
 FROM sleep_stages WHERE stage <> 'InBed'
), events AS (
 SELECT subject_id,source_name,wake_date,
   CASE WHEN signum=1 THEN start_at ELSE end_at END AS moment,
   sum(CASE WHEN stage='Awake' THEN 0 ELSE signum END) AS asleep_delta,
   sum(CASE WHEN stage='Awake' THEN signum ELSE 0 END) AS awake_delta
 FROM samples CROSS JOIN (VALUES (1),(-1)) AS directions(signum)
 GROUP BY 1,2,3,4
), spans AS (
 SELECT *,lead(moment) OVER w AS until_at,
   sum(asleep_delta) OVER w AS asleep_count,sum(awake_delta) OVER w AS awake_count
 FROM events WINDOW w AS (PARTITION BY subject_id,source_name,wake_date ORDER BY moment)
)
SELECT subject_id,source_name,wake_date,min(moment) AS first_sleep,max(until_at) AS last_sleep_end,
 sum(epoch(until_at-moment))/60 AS asleep_minutes
FROM spans WHERE asleep_count>0 AND awake_count=0 AND until_at>moment
GROUP BY 1,2,3;
