from datetime import date

import pytest

DAY = "2026-12-06"
TABLE = "my-project.nasa_neo.approaches"
PROCESSED_URI = f"gs://test-bucket/processed/neows/{DAY}/neo.ndjson"


class FakeRequest:
    def __init__(self, body):
        self.body = body

    def get_json(self, silent=False):
        return self.body


class FakeJob:
    def __init__(self, output_rows=4, error=None):
        self.output_rows = output_rows
        self.error = error

    def result(self):
        if self.error:
            raise self.error


class FakeClient:
    """Records what load asked BigQuery to do, instead of calling it."""

    def __init__(self, job):
        self.job = job
        self.calls = []

    def load_table_from_uri(self, source_uris, destination, job_id=None, job_config=None):
        self.calls.append({"source_uri": source_uris, "destination": destination, "job_config": job_config})
        return self.job


def test_partition_id(load_fn):
    assert load_fn.partition_id(TABLE, date(2026, 12, 6)) == "my-project.nasa_neo.approaches$20261206"


def test_parse_request_accepts_transform_output(load_fn):
    day, uri = load_fn.parse_request({"date": DAY, "processed_uri": PROCESSED_URI, "row_count": 4})
    assert day == date(2026, 12, 6)
    assert uri == PROCESSED_URI


@pytest.mark.parametrize("body", [
    None,
    {"date": DAY},
    {"processed_uri": PROCESSED_URI},
    {"date": "06-12-2026", "processed_uri": PROCESSED_URI},
    {"date": DAY, "processed_uri": "/tmp/neo.ndjson"},
])
def test_parse_request_rejects_bad_input(load_fn, body):
    with pytest.raises(ValueError):
        load_fn.parse_request(body)


def test_job_config_reads_ndjson_and_replaces_the_day(load_fn):
    config = load_fn.job_config()
    assert config.source_format == "NEWLINE_DELIMITED_JSON"
    assert config.write_disposition == "WRITE_TRUNCATE"


def test_load_runs_job_into_that_days_partition(load_fn, monkeypatch):
    client = FakeClient(FakeJob(output_rows=4))
    monkeypatch.setenv("BIG_QUERY_TABLE", TABLE)
    monkeypatch.setattr(load_fn, "get_bigquery_client", lambda: client)

    result = load_fn.load(FakeRequest({"date": DAY, "processed_uri": PROCESSED_URI, "row_count": 4}))

    assert result == {"date": DAY, "table": f"{TABLE}$20261206", "rows_loaded": 4}
    (call,) = client.calls
    assert call["source_uri"] == PROCESSED_URI
    assert call["destination"] == f"{TABLE}$20261206"
    assert call["job_config"].write_disposition == "WRITE_TRUNCATE"


def test_load_fails_loudly_when_bigquery_rejects_the_file(load_fn, monkeypatch):
    client = FakeClient(FakeJob(error=RuntimeError("Provided Schema does not match Table")))
    monkeypatch.setenv("BIG_QUERY_TABLE", TABLE)
    monkeypatch.setattr(load_fn, "get_bigquery_client", lambda: client)

    with pytest.raises(RuntimeError):
        load_fn.load(FakeRequest({"date": DAY, "processed_uri": PROCESSED_URI}))


def test_load_returns_400_on_bad_input(load_fn):
    body, status = load_fn.load(FakeRequest({"date": DAY}))
    assert status == 400
    assert "error" in body