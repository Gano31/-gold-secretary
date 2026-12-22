import json
from datetime import datetime, timedelta, timezone

import pytest

from bot import messages
from services import news_templates
from services.news_calendar import DAY_BEFORE, SOON, Event, NewsNotifier, load_events

UTC = timezone.utc
RELEASE = datetime(2026, 12, 10, 13, 30, tzinfo=UTC)


class FakeDb:
    def chat_ids(self):
        return []


class FakeCpi:
    def __init__(self, snap):
        self.snap, self.calls = snap, []

    def get(self, year, month):
        self.calls.append((year, month))
        return self.snap


def make(provider=None, **ev):
    event = Event(id="cpi", type="CPI", title="ดัชนีราคาผู้บริโภค (CPI) สหรัฐ เดือน พ.ย.", time_utc=RELEASE,
                  ref_year=2026, ref_month=11, **ev)
    return NewsNotifier(FakeDb(), [event], lambda *a: None, data_provider=provider)


def test_before_release_shows_forecast_previous_and_countdown_without_calling_bls():
    cpi = FakeCpi({"actual": 2.7, "previous": 3.0})
    n = make(cpi, forecast=2.9, previous=3.0)
    text = messages.news_overview(n.overview_items(now=RELEASE - timedelta(days=4, hours=23)))
    assert "คาดการณ์ 2.9% | ก่อนหน้า 3.0% | จริง —" in text
    assert "⏳ อีก 4 วัน 23 ชม." in text
    assert "พฤ. 10 ธ.ค. 2569 · 20:30 น." in text and cpi.calls == []


def test_after_release_shows_actual_and_surprise():
    n = make(FakeCpi({"actual": 3.1, "previous": 2.5}), forecast=2.9, previous=3.0)
    text = messages.news_overview(n.overview_items(now=RELEASE + timedelta(hours=2)))
    assert "จริง 3.1%" in text and "สูงกว่าคาด +0.2" in text
    assert "ก่อนหน้า 3.0%" in text


def test_released_but_bls_not_ready_and_computed_previous_fallback():
    n = make(FakeCpi({"actual": None, "previous": 2.5}), forecast=2.9)
    text = messages.news_overview(n.overview_items(now=RELEASE + timedelta(minutes=1)))
    assert "จริง —" in text and "รอตัวเลขจริงจาก BLS" in text and "ก่อนหน้า 2.5%" in text


def test_old_events_drop_out_and_empty_message():
    n = make(FakeCpi({"actual": 3.1, "previous": 2.5}), forecast=2.9)
    assert n.overview_items(now=RELEASE + timedelta(hours=25)) == []
    assert "ไม่มีข่าวสำคัญ" in messages.news_overview([])


def test_event_without_ref_or_provider_has_no_actual_column():
    n = make(None, forecast=2.9, previous=3.0)
    text = messages.news_overview(n.overview_items(now=RELEASE + timedelta(hours=1)))
    assert "จริง" not in text and "คาดการณ์ 2.9% | ก่อนหน้า 3.0%" in text


def test_reminder_texts_include_figures_but_not_actual():
    n = NewsNotifier(FakeDb(), [], lambda *a: None, clock=lambda: RELEASE - timedelta(minutes=10),
                     data_provider=FakeCpi({"actual": 9.9, "previous": 1.0}))
    ev = Event(id="c", type="CPI", title="CPI", time_utc=RELEASE, ref_year=2026, ref_month=11,
               forecast=2.9, previous=3.0)
    for kind in (DAY_BEFORE, SOON):
        text = n.build_text(ev, kind)
        assert "<code>2.9%</code>" in text and "<code>3.0%</code>" in text and "9.9" not in text
    assert news_templates.DISCLAIMER in text


def test_loader_reads_optional_fields_and_rejects_bad_ones(tmp_path):
    def write(ev):
        p = tmp_path / "c.json"
        p.write_text(json.dumps({"events": [ev]}), encoding="utf-8")
        return str(p)
    base = {"id": "a", "type": "cpi", "title": "t", "time_utc": "2026-12-10T13:30:00Z"}
    e = load_events(write({**base, "ref_year": 2026, "ref_month": 11, "forecast": 2.9, "previous": None}))[0]
    assert (e.ref_year, e.ref_month, e.forecast, e.previous) == (2026, 11, 2.9, None)
    assert load_events(write(base))[0].forecast is None
    for bad in ({"forecast": "2.9"}, {"ref_year": 2026}, {"ref_year": 2026, "ref_month": 13}):
        with pytest.raises(ValueError):
            load_events(write({**base, **bad}))


def test_real_calendar_file_loads():
    events = load_events("data/news_calendar.json")
    cpi = [e for e in events if e.type == "CPI"]
    assert cpi and all(e.ref_year and e.ref_month for e in cpi)