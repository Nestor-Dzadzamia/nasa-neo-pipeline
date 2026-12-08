import json
import os
from datetime import date, timezone, datetime

import functions_framework
from google.cloud import storage

_storage_client = None

def get_client():
    global _storage_client

    if _storage_client is None:
        _storage_client = storage.Client()
    return _storage_client

def parse_request(payload) -> tuple[date, str]:
    if not isinstance(payload, dict) or "date" not in payload or "raw_uri" not in payload:
        raise ValueError('body must be JSON like {"date": "YYYY-MM-DD", "raw_uri": "gs://..."}')

    day = date.fromisoformat(str(payload["date"]))
    raw_uri = str(payload["raw_uri"])

    if not raw_uri.startswith("gs://"):
        raise ValueError('raw_uri must start with "gs://"')

    return day, raw_uri


def to_row(neo: dict, day: date, ingested_at: str) -> dict:
    approach = neo["close_approach_data"][0]
    diameter = neo["estimated_diameter"]["meters"]

    return {
        "approach_date": day.isoformat(),
        "neo_id": neo["id"],
        "name": neo["name"],
        "diameter_min_m": diameter["estimated_diameter_min"],
        "diameter_max_m": diameter["estimated_diameter_max"],
        "is_potentially_hazardous": neo["is_potentially_hazardous_asteroid"],
        "orbit_class_type": neo["orbital_data"]["orbit_class"]["orbit_class_type"],
        "miss_distance_km": float(
            approach["miss_distance"]["kilometers"]
        ),
        "relative_velocity_kps": float(
            approach["relative_velocity"]["kilometers_per_second"]
        ),
        "ingested_at": ingested_at,
    }

def build_rows(feed: dict, day: date, ingested_at: str) -> list[dict]:
    return [to_row(neo, day, ingested_at) for neo in feed["near_earth_objects"].get(day.isoformat(), [])]

def to_ndjson(rows: list[dict]) -> str:
    return "".join(json.dumps(row) + "\n" for row in rows)

def processed_path(day: date) -> str:
    return f"processed/neows/{day.isoformat()}/neo.ndjson"

def read_raw(raw_uri: str) -> dict:
    return json.loads(storage.Blob.from_string(raw_uri, client=get_client()).download_as_text())

def save_processed(path: str, text: str) -> str:
    bucket = os.environ["BUCKET"]

    get_client().bucket(bucket).blob(path).upload_from_string(text, content_type="application/x-ndjson")
    return f"gs://{bucket}/{path}"


@functions_framework.http
def transform(request):
    try:
        day, raw_uri = parse_request(request.get_json(silent=True))
    except ValueError as e:
        return {"error": str(e)}, 400

    ingested_at = datetime.now(timezone.utc).isoformat()
    rows = build_rows(read_raw(raw_uri), day, ingested_at)
    uri = save_processed(processed_path(day), to_ndjson(rows))

    print(f"transform {day}: {len(rows)} rows -> {uri}")

    return {
        "date": day.isoformat(),
        "processed_uri": uri,
        "row_count": len(rows)
    }




