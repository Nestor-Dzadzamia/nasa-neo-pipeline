CREATE OR REPLACE VIEW `nasa-neo-pipeline-1337.nasa_neo.fact_approach` AS
SELECT
  approach_date,
  neo_id,
  miss_distance_km,
  relative_velocity_kps
FROM `nasa-neo-pipeline-1337.nasa_neo.approaches`;

CREATE OR REPLACE VIEW `nasa-neo-pipeline-1337.nasa_neo.dim_asteroid` AS
WITH latest AS (
  SELECT
    *,
    ROW_NUMBER() OVER (PARTITION BY neo_id ORDER BY approach_date DESC, ingested_at DESC) AS rn
  FROM `nasa-neo-pipeline-1337.nasa_neo.approaches`
)
SELECT
  neo_id,
  name,
  diameter_min_m,
  diameter_max_m,
  CASE
    WHEN (diameter_min_m + diameter_max_m) / 2 < 25   THEN 'under 25 m'
    WHEN (diameter_min_m + diameter_max_m) / 2 < 140  THEN '25-140 m'
    WHEN (diameter_min_m + diameter_max_m) / 2 < 1000 THEN '140 m-1 km'
    ELSE 'over 1 km'
  END AS size_class,
  is_potentially_hazardous,
  orbit_class_type,
  CASE orbit_class_type
    WHEN 'APO' THEN 'Apollo'
    WHEN 'ATE' THEN 'Aten'
    WHEN 'AMO' THEN 'Amor'
    WHEN 'IEO' THEN 'Atira'
    ELSE orbit_class_type
  END AS orbit_class_name
FROM latest
WHERE rn = 1;

CREATE OR REPLACE VIEW `nasa-neo-pipeline-1337.nasa_neo.dim_date` AS
SELECT DISTINCT
  approach_date                               AS date,
  EXTRACT(YEAR FROM approach_date)            AS year,
  EXTRACT(MONTH FROM approach_date)           AS month,
  FORMAT_DATE('%B', approach_date)            AS month_name,
  EXTRACT(ISOWEEK FROM approach_date)         AS iso_week,
  FORMAT_DATE('%A', approach_date)            AS day_name,
  EXTRACT(DAYOFWEEK FROM approach_date) IN (1, 7) AS is_weekend
FROM `nasa-neo-pipeline-1337.nasa_neo.approaches`;