import os
from datetime import date

import functions_framework
from google.cloud import bigquery

_bigquery_client = None

def get_bigquery_client():
    global _bigquery_client
    if _bigquery_client is None:
        _bigquery_client =  bigquery.Client()

    return _bigquery_client

def parse_request(payload) -> tuple[date, str]:
    if not isinstance(payload, dict) or "date" not in payload or "processed_uri" not in payload:
        raise ValueError('body must be JSON like {"date": "YYYY-MM-DD", "processed_uri": "gs://..."}')

    day = date.fromisoformat(str(payload["date"]))
    processed_uri = str(payload["processed_uri"])

    if not processed_uri.startswith("gs://"):
        raise ValueError('processed_uri must start with "gs://"')

    return day, processed_uri

def partition_id(table: str, day: date) -> str:
    return f"{table}${day:%Y%m%d}"

def job_config() -> bigquery.LoadJobConfig:
    return bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )

@functions_framework.http
def load(request):
    try:
        day, processed_uri = parse_request(request.get_json(silent=True))
    except ValueError as e:
        return {"error": str(e)}, 400

    destination = partition_id(os.environ["BIG_QUERY_TABLE"], day)
    job = get_bigquery_client().load_table_from_uri(processed_uri, destination, job_config=job_config())
    job.result()

    print(f"load {day}: {job.output_rows} rows -> {destination}")
    return {
        "date": day.isoformat(),
        "table": destination,
        "rows_loaded": job.output_rows,
    }
