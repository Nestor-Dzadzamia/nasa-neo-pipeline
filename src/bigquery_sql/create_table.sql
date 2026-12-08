CREATE TABLE IF NOT EXISTS `nasa-neo-pipeline-1337.nasa_neo.approaches` (
  approach_date            DATE      NOT NULL OPTIONS (description = 'Day of the close approach, also the partition key'),
  neo_id                   STRING    NOT NULL OPTIONS (description = 'NASA NEO id (JPL SPK-ID)'),
  name                     STRING,
  diameter_min_m           FLOAT64   OPTIONS (description = 'Estimated diameter, lower bound, meters'),
  diameter_max_m           FLOAT64   OPTIONS (description = 'Estimated diameter, upper bound, meters'),
  is_potentially_hazardous BOOL,
  orbit_class_type         STRING    OPTIONS (description = 'APO, ATE, AMO or IEO'),
  miss_distance_km         FLOAT64,
  relative_velocity_kps    FLOAT64   OPTIONS (description = 'Speed relative to Earth, km/s'),
  ingested_at              TIMESTAMP NOT NULL OPTIONS (description = 'When the pipeline processed this row')
)
PARTITION BY approach_date
CLUSTER BY neo_id
OPTIONS (description = 'One row per asteroid close approach to Earth. Loaded one partition per day.');