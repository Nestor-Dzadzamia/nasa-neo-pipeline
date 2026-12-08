CREATE OR REPLACE TABLE FUNCTION `nasa-neo-pipeline-1337.nasa_neo.missing_dates`(lookback_days INT64)
OPTIONS (description = 'Days from D-N to D-1 (UTC) that have no rows in approaches')
AS
SELECT day AS missing_date
FROM UNNEST(GENERATE_DATE_ARRAY(
       DATE_SUB(CURRENT_DATE(), INTERVAL lookback_days DAY),
       DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY))) AS day
WHERE day NOT IN (
  SELECT DISTINCT approach_date
  FROM `nasa-neo-pipeline-1337.nasa_neo.approaches`
  WHERE approach_date >= DATE_SUB(CURRENT_DATE(), INTERVAL lookback_days DAY)
);