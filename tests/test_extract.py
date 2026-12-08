import json
from datetime import date, timedelta

import pytest

FAKE_API_KEY = "TEST_KEY_123"
DAY = "2026-12-06"

# shaped like a real noews reply: NASA puts the key into every link.
FAKE_FEED = json.dumps({
    "links": {"self": f"http://api.nasa.gov/neo/rest/v1/feed?start_date={DAY}&api_key={FAKE_API_KEY}"},
    "element_count": 2,
    "near_earth_objects": {
        DAY: [
            {"id": "3576960", "links": {"self": f"http://api.nasa.gov/neo/rest/v1/neo/3576960?api_key={FAKE_API_KEY}"}},
            {"id": "3654342", "links": {"self": f"http://api.nasa.gov/neo/rest/v1/neo/3654342?api_key={FAKE_API_KEY}"}},
        ]
    },
})


class FakeRequest:
    def __init__(self, body):
        self.body = body

    def get_json(self, silent=False):
        return self.body


class FakeBucket:
    def __init__(self):
        self.files = {}

    def blob(self, path):
        bucket = self

        class Blob:
            def upload_from_string(self, data, content_type=None):
                bucket.files[path] = data

        return Blob()


def test_raw_path(extract_fn):
    assert extract_fn.raw_path(date(2026, 12, 6)) == "raw/neows/date=2026-12-06/feed.json"


def test_parse_day_accepts_iso_date(extract_fn):
    assert extract_fn.parse_day({"date": DAY}) == date(2026, 12, 6)


@pytest.mark.parametrize("body", [
    None,
    {},
    {"day": DAY},
    {"date": "06-12-2026"},
    {"date": (date.today() + timedelta(days=1)).isoformat()},
])
def test_parse_day_rejects_bad_input(extract_fn, body):
    with pytest.raises(ValueError):
        extract_fn.parse_day(body)


def test_redact_removes_every_copy_of_the_key(extract_fn):
    assert FAKE_API_KEY not in extract_fn.remove_api_key_from_response(FAKE_FEED, FAKE_API_KEY)


def test_fetch_feed_sends_key_in_header_not_url(extract_fn, monkeypatch):
    seen = {}

    class FakeResponse:
        text = FAKE_FEED

        def raise_for_status(self):
            pass

    def fake_get(url, params, headers, timeout):
        seen.update(url=url, params=params, headers=headers)
        return FakeResponse()

    monkeypatch.setattr(extract_fn.requests, "get", fake_get)
    extract_fn.fetch_feed(date(2026, 12, 6), FAKE_API_KEY)

    assert seen["headers"] == {"X-Api-Key": FAKE_API_KEY}
    assert FAKE_API_KEY not in json.dumps(seen["params"])
    assert seen["params"]["detailed"] == "true"


def test_extract_saves_redacted_feed_and_returns_uri(extract_fn, monkeypatch):
    bucket = FakeBucket()
    monkeypatch.setenv("BUCKET", "test-bucket")
    monkeypatch.setenv("NASA_API_KEY", FAKE_API_KEY + "\n")  # trailing newline from Secret Manager
    monkeypatch.setattr(extract_fn, "fetch_feed", lambda day, key: FAKE_FEED)
    monkeypatch.setattr(extract_fn, "get_bucket", lambda: bucket)

    result = extract_fn.extract(FakeRequest({"date": DAY}))

    assert result == {
        "date": DAY,
        "raw_uri": f"gs://test-bucket/raw/neows/date={DAY}/feed.json",
        "neo_count": 2,
    }
    saved = bucket.files[f"raw/neows/date={DAY}/feed.json"]
    assert FAKE_API_KEY not in saved
    assert "removed" in saved


def test_extract_returns_400_on_bad_date(extract_fn):
    body, status = extract_fn.extract(FakeRequest({"date": "yesterday"}))
    assert status == 400
    assert "error" in body