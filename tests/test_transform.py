import json
import re
from datetime import date
from pathlib import Path

import pytest

DAY = "2026-12-06"
INGESTED_AT = "2026-12-08T18:00:00+00:00"
CREATE_TABLE_SQL = Path(__file__).resolve().parents[1] / "src" / "bigquery_sql" / "create_table.sql"


def fake_neo(neo_id, name, hazardous=False, orbit="APO"):
    return {
        "id": neo_id,
        "name": name,
        "is_potentially_hazardous_asteroid": hazardous,
        "estimated_diameter": {"meters": {"estimated_diameter_min": 96.5061469579, "estimated_diameter_max": 215.7943048444}},
        "close_approach_data": [{
            "close_approach_date": DAY,
            "miss_distance": {"kilometers": "40363523.924858846"},
            "relative_velocity": {"kilometers_per_second": "15.3607899611"},
        }],
        "orbital_data": {"orbit_class": {"orbit_class_type": orbit}},
    }


FAKE_FEED = {"near_earth_objects": {DAY: [fake_neo("3576960", "(2011 QE38)", orbit="AMO"),
                                          fake_neo("3654342", "(2013 XF4)", hazardous=True, orbit="ATE")]}}


class FakeRequest:
    def __init__(self, body):
        self.body = body

    def get_json(self, silent=False):
        return self.body


def table_columns():
    return re.findall(r"^\s+([a-z_]+)\s+(?:DATE|STRING|FLOAT64|BOOL|TIMESTAMP)\b", CREATE_TABLE_SQL.read_text(), re.M)


def test_processed_path(transform_fn):
    assert transform_fn.processed_path(date(2026, 12, 6)) == "processed/neows/2026-12-06/neo.ndjson"


def test_parse_request_accepts_extract_output(transform_fn):
    day, uri = transform_fn.parse_request({"date": DAY, "raw_uri": "gs://b/raw.json", "neo_count": 2})
    assert day == date(2026, 12, 6)
    assert uri == "gs://b/raw.json"


@pytest.mark.parametrize("body", [
    None,
    {"date": DAY},
    {"raw_uri": "gs://b/raw.json"},
    {"date": "06-12-2026", "raw_uri": "gs://b/raw.json"},
    {"date": DAY, "raw_uri": "/tmp/raw.json"},
])
def test_parse_request_rejects_bad_input(transform_fn, body):
    with pytest.raises(ValueError):
        transform_fn.parse_request(body)


def test_rows_have_exactly_the_table_columns(transform_fn):
    rows = transform_fn.build_rows(FAKE_FEED, date(2026, 12, 6), INGESTED_AT)
    assert len(table_columns()) == 10
    for row in rows:
        assert list(row) == table_columns()


def test_to_row_maps_and_converts_values(transform_fn):
    row = transform_fn.build_rows(FAKE_FEED, date(2026, 12, 6), INGESTED_AT)[1]
    assert row == {
        "approach_date": DAY,
        "neo_id": "3654342",
        "name": "(2013 XF4)",
        "diameter_min_m": 96.5061469579,
        "diameter_max_m": 215.7943048444,
        "is_potentially_hazardous": True,
        "orbit_class_type": "ATE",
        "miss_distance_km": 40363523.924858846,
        "relative_velocity_kps": 15.3607899611,
        "ingested_at": INGESTED_AT,
    }


def test_missing_day_gives_no_rows(transform_fn):
    assert transform_fn.build_rows(FAKE_FEED, date(2026, 12, 7), INGESTED_AT) == []


def test_to_ndjson_is_one_json_object_per_line(transform_fn):
    text = transform_fn.to_ndjson([{"a": 1}, {"a": 2}])
    assert text == '{"a": 1}\n{"a": 2}\n'


def test_transform_reads_raw_saves_ndjson_and_returns_uri(transform_fn, monkeypatch):
    saved = {}
    monkeypatch.setattr(transform_fn, "read_raw", lambda uri: FAKE_FEED)
    monkeypatch.setattr(transform_fn, "save_processed",
                        lambda path, text: saved.update(path=path, text=text) or f"gs://test-bucket/{path}")

    result = transform_fn.transform(FakeRequest({"date": DAY, "raw_uri": f"gs://test-bucket/raw/neows/{DAY}/feed.json"}))

    assert result == {
        "date": DAY,
        "processed_uri": f"gs://test-bucket/processed/neows/{DAY}/neo.ndjson",
        "row_count": 2,
    }
    lines = saved["text"].splitlines()
    assert [json.loads(line)["neo_id"] for line in lines] == ["3576960", "3654342"]


def test_transform_returns_400_on_bad_input(transform_fn):
    body, status = transform_fn.transform(FakeRequest({"date": DAY}))
    assert status == 400
    assert "error" in body