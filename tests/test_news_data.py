import pytest

from services import news_data
from services.news_data import CpiProvider, NewsDataError, cpi_snapshot, cpi_yoy, parse_cpi_index


def body(rows):
    return {"status": "REQUEST_SUCCEEDED",
            "Results": {"series": [{"data": [{"year": str(y), "period": p, "value": v} for y, p, v in rows]}]}}


ROWS = [(2026, "M11", "308.1"), (2026, "M10", "-"), (2026, "M12", "310.0"), (2026, "M13", "305.0"),
        (2025, "M11", "300.0"), (2025, "M12", "302.0"), (2026, "M01", "303.0"), (2025, "M01", "296.0")]


def test_parse_skips_annual_average_and_missing_values():
    idx = parse_cpi_index(body(ROWS))
    assert idx[(2026, 11)] == 308.1
    assert (2026, 10) not in idx and (2026, 13) not in idx


def test_parse_rejects_bad_status_and_shape():
    with pytest.raises(NewsDataError):
        parse_cpi_index({"status": "REQUEST_NOT_PROCESSED", "message": ["x"]})
    with pytest.raises(NewsDataError):
        parse_cpi_index({"status": "REQUEST_SUCCEEDED", "Results": {}})


def test_yoy_and_missing():
    idx = parse_cpi_index(body(ROWS))
    assert cpi_yoy(idx, 2026, 11) == 2.7
    assert cpi_yoy(idx, 2026, 10) is None
    assert cpi_yoy(idx, 2026, 5) is None


def test_snapshot_previous_across_year_boundary():
    idx = parse_cpi_index(body(ROWS))
    snap = cpi_snapshot(idx, 2026, 1)  # ไม่มีดัชนี ธ.ค. 2024
    assert snap["actual"] == round((303.0 / 296.0 - 1) * 100, 1)
    assert snap["previous"] is None


def test_provider_caches_actual_and_retries_when_missing(monkeypatch):
    calls = []
    results = [body([(2025, "M11", "300.0")]), body(ROWS)]

    def fake_fetch(year, api_key=None, **kw):
        calls.append(year)
        return parse_cpi_index(results[min(len(calls) - 1, 1)])

    monkeypatch.setattr(news_data, "fetch_cpi_index", fake_fetch)
    t = [0.0]
    p = CpiProvider(retry_seconds=30, clock=lambda: t[0])
    assert p.get(2026, 11)["actual"] is None
    t[0] = 10; p.get(2026, 11); assert len(calls) == 1
    t[0] = 40; assert p.get(2026, 11)["actual"] == 2.7 and len(calls) == 2
    t[0] = 400; p.get(2026, 11); assert len(calls) == 2


def test_provider_survives_fetch_error(monkeypatch):
    def boom(year, api_key=None, **kw):
        raise NewsDataError("down")
    monkeypatch.setattr(news_data, "fetch_cpi_index", boom)
    assert CpiProvider().get(2026, 11) == {"actual": None, "previous": None}