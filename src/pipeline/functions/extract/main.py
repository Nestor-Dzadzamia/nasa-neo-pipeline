import json
import os
from datetime import date

import functions_framework
import requests
from google.cloud import storage

NEOWS_URL  = "https://api.nasa.gov/neo/rest/v1/feed"
TIMEOUT_SECONDS = 30

_storage_client = None

def get_bucket():
    global _storage_client

    if _storage_client is None:
        _storage_client = storage.Client()
    return _storage_client.bucket(os.environ["BUCKET"])


def parse_day(payload) -> date:
    if not isinstance(payload, dict) or "date" not in payload:
        raise ValueError('body must be json like {"date": "YYYY-MM-DD"}')

    day = date.fromisoformat(str(payload["date"]))

    if day > date.today():
        raise ValueError(f'{day} is in the future, it must be in the past')

    return day

def fetch_feed(day: date, api_key: str) -> str:
    response = requests.get(
        NEOWS_URL,
        params={
            "start_date": day.isoformat(),
            "end_date": day.isoformat(),
            "detailed": "true"
        },
        headers={"X-Api-Key": api_key},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    return response.text

def remove_api_key_from_response(text: str, secret: str) -> str:
    return text.replace(secret, "removed")

def count_neos(text: str, day: date) -> int:
    feed = json.loads(text)
    return len(feed["near_earth_objects"].get(day.isoformat(), []))

def raw_path(day: date) -> str:
    return f"raw/neows/date={day.isoformat()}/feed.json"


@functions_framework.http
def extract(request):
    try:
        day = parse_day(request.get_json(silent=True))
    except ValueError as e:
        return {"error": str(e)}, 400

    api_key = os.environ["NASA_API_KEY"].strip()
    text = remove_api_key_from_response(fetch_feed(day, api_key), api_key)
    neo_count = count_neos(text, day)

    path = raw_path(day)
    get_bucket().blob(path).upload_from_string(text, content_type="application/json")
    uri = f"gs://{os.environ['BUCKET']}/{path}"

    print(f"extract {day}: {neo_count} NEOs -> {uri}")
    return {"date": day.isoformat(), "raw_uri": uri, "neo_count": neo_count}