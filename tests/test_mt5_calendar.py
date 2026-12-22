from datetime import datetime, timedelta, timezone

import pytest

from services.mt5_calendar import merge, parse_export
from services.news_calendar import Event, NewsNotifier
from tests.helpers import Outbox, make_db

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


def row(id, name, time_utc, period="2026.12.01", multiplier="CALENDAR_MULTIPLIER_NONE", **values):
    base = {"actual": None, "forecast": None, "previous": None}
    return {"id": id, "code": "x", "name": name, "time_utc": time_utc, "period": period,
            "multiplier": multiplier, **base, **values}


EXPORT = {"exported_at_utc": "2026-12-22T11:59:00Z", "events": [
    row(1, "Nonfarm Payrolls", "2027-01-08T13:30:00Z", multiplier="CALENDAR_MULTIPLIER_THOUSANDS",
        forecast=55.0, previous=-6.0),
    row(2, "CPI y/y", "2027-01-13T13:30:00Z", forecast=3.6, previous=3.7),
    row(3, "Fed Interest Rate Decision", "2027-01-27T19:00:00Z", period="2027.01.01", forecast=3.5),
    row(4, "ISM Manufacturing PMI", "2027-01-04T15:00:00Z", forecast=48.5),
]}


def test_parse_maps_known_events_and_reports_unknown():
    events, unknown = parse_export(EXPORT, NOW)
    by_type = {e.type: e for e in events}
    assert set(by_type) == {"NFP", "CPI", "FOMC"} and unknown == ["ISM Manufacturing PMI"]
    nfp = by_type["NFP"]
    assert (nfp.forecast, nfp.previous, nfp.unit) == (55, -6, "K")
    assert (nfp.ref_year, nfp.ref_month) == (2026, 12) and "ธ.ค." in nfp.title
    assert by_type["FOMC"].ref_year is None  # BLS ไม่มีข้อมูลดอกเบี้ย


def test_nfp_in_people_is_converted_to_thousands():
    data = {"events": [row(1, "Nonfarm Payrolls", "2027-01-08T13:30:00Z", actual=119000.0)]}
    assert parse_export(data)[0][0].actual == 119


def test_parse_rejects_bad_shape():
    with pytest.raises(ValueError):
        parse_export({"oops": []})


def test_merge_prefers_manual_values_but_takes_mt5_time():
    auto, _ = parse_export(EXPORT, NOW)
    manual = [Event("cpi-2027-01-13", "CPI", "CPI กรอกเอง", datetime(2027, 1, 13, 13, 0, tzinfo=timezone.utc),
                    forecast=3.5, ref_year=2026, ref_month=12),
              Event("pce-2027-01-29", "PCE", "PCE กรอกเอง", datetime(2027, 1, 29, 13, 30, tzinfo=timezone.utc))]
    merged = merge(manual, auto)
    cpi = next(e for e in merged if e.type == "CPI")
    assert cpi.id == "cpi-2027-01-13" and cpi.title == "CPI กรอกเอง"
    assert cpi.time_utc.hour == 13 and cpi.time_utc.minute == 30
    assert (cpi.forecast, cpi.previous) == (3.5, 3.7)
    assert [e.type for e in merged] == ["NFP", "CPI", "FOMC", "PCE"]


def test_notifier_reloads_events_periodically():
    calls = []

    def loader():
        calls.append(1)
        return [Event("e1", "CPI", "ใหม่", NOW + timedelta(days=1))]

    clock = [NOW]
    notifier = NewsNotifier(make_db(), [], Outbox(), clock=lambda: clock[0], loader=loader, reload_seconds=300)
    notifier.tick(NOW + timedelta(seconds=10))
    assert calls == [] and notifier.events == []
    notifier.tick(NOW + timedelta(seconds=301))
    assert len(calls) == 1 and notifier.events[0].title == "ใหม่"


def test_notifier_keeps_old_events_when_reload_fails():
    def broken():
        raise ValueError("ไฟล์พัง")

    old = [Event("e1", "CPI", "เดิม", NOW + timedelta(days=1))]
    notifier = NewsNotifier(make_db(), old, Outbox(), clock=lambda: NOW, loader=broken, reload_seconds=0)
    notifier.tick(NOW + timedelta(seconds=1))
    assert notifier.events == old
