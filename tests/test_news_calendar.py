import json
import os
from datetime import datetime, timedelta, timezone

import pytest
from tests.helpers import Outbox, make_db

from services.news_calendar import (DAY_BEFORE, SOON, Event, NewsNotifier, format_thai_datetime,
                                    load_events, parse_utc)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = datetime(2026, 12, 4, 13, 30, tzinfo=timezone.utc)
EVENT = Event("nfp-2026-12-04", "NFP", "ตัวเลขการจ้างงาน NFP", T)


def write_json(tmp, data):
    path = os.path.join(tmp, "cal.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    return path


def make_notifier(db, outbox, extra=()):
    return NewsNotifier(db, [EVENT], outbox, extra_chat_ids=extra)


def test_utc_to_thai_time_conversion():
    assert format_thai_datetime(T) == "ศ. 4 ธ.ค. 20:30 น."
    # ข้ามวัน
    late = datetime(2026, 12, 4, 20, 0, tzinfo=timezone.utc)
    assert format_thai_datetime(late) == "ส. 5 ธ.ค. 03:00 น."


def test_parse_utc_requires_timezone():
    assert parse_utc("2026-12-04T13:30:00Z") == T
    assert parse_utc("2026-12-04T20:30:00+07:00") == T
    with pytest.raises(ValueError):
        parse_utc("2026-12-04T13:30:00")


def test_load_events_validation():
    import tempfile
    tmp = tempfile.mkdtemp()
    ok = write_json(tmp, {"events": [
        {"id": "b", "type": "cpi", "title": "B", "time_utc": "2026-12-10T13:30:00Z"},
        {"id": "a", "type": "NFP", "title": "A", "time_utc": "2026-12-04T13:30:00Z"}]})
    events = load_events(ok)
    assert [e.id for e in events] == ["a", "b"]
    assert events[1].type == "CPI"
    with pytest.raises(ValueError):
        load_events(write_json(tmp, {"events": [
            {"id": "a", "type": "NFP", "title": "A", "time_utc": "2026-12-04T13:30:00Z"},
            {"id": "a", "type": "CPI", "title": "B", "time_utc": "2026-12-10T13:30:00Z"}]}))
    with pytest.raises(ValueError):
        load_events(write_json(tmp, {"events": [{"id": "a", "type": "NFP", "title": "A"}]}))
    with pytest.raises(ValueError):
        load_events(write_json(tmp, {"events": [
            {"id": "a", "type": "NFP", "title": "A", "time_utc": "2026-12-04T13:30:00"}]}))
    with pytest.raises(ValueError):
        load_events(write_json(tmp, [1, 2]))


def test_shipped_calendar_file_is_valid():
    events = load_events(os.path.join(ROOT, "data", "news_calendar.json"))
    assert len(events) >= 4
    assert all(e.time_utc.tzinfo is not None for e in events)
    assert all((e.time_utc.hour, e.time_utc.minute) == (13, 30) for e in events)  # 08:30 ET


def test_due_windows():
    n = make_notifier(make_db(), Outbox())
    assert n.due(T - timedelta(hours=25)) == []
    assert n.due(T - timedelta(hours=24)) == [(EVENT, DAY_BEFORE)]
    assert n.due(T - timedelta(hours=23)) == [(EVENT, DAY_BEFORE)]
    assert n.due(T - timedelta(minutes=16)) == [(EVENT, DAY_BEFORE)]
    assert n.due(T - timedelta(minutes=15)) == [(EVENT, SOON)]
    assert n.due(T - timedelta(minutes=1)) == [(EVENT, SOON)]
    assert n.due(T) == []
    assert n.due(T + timedelta(minutes=5)) == []


def test_notify_one_day_and_15_minutes_before():
    db, outbox = make_db(), Outbox()
    db.register_chat(1)
    n = make_notifier(db, outbox)
    assert n.tick(now=T - timedelta(hours=25)) == 0
    assert n.tick(now=T - timedelta(hours=23)) == 1
    assert "ภายใน 24 ชั่วโมง" in outbox.texts()[0] and "20:30" in outbox.texts()[0]
    assert n.tick(now=T - timedelta(minutes=14)) == 1
    assert "15 นาที" in outbox.texts()[1]
    assert "ไม่ใช่สัญญาณซื้อขาย" in outbox.texts()[1]


def test_news_not_notified_twice():
    db, outbox = make_db(), Outbox()
    db.register_chat(1)
    n = make_notifier(db, outbox)
    for minutes in (1380, 1370, 1000, 600):
        n.tick(now=T - timedelta(minutes=minutes))
    assert len(outbox.sent) == 1
    n2 = make_notifier(db, outbox)
    n2.tick(now=T - timedelta(minutes=500))
    assert len(outbox.sent) == 1


def test_no_stale_notification_after_window_passed():
    db, outbox = make_db(), Outbox()
    db.register_chat(1)
    n = make_notifier(db, outbox)
    assert n.tick(now=T - timedelta(minutes=10)) == 1
    assert "15 นาที" in outbox.texts()[0]
    assert n.tick(now=T + timedelta(minutes=1)) == 0


def test_no_chats_means_nothing_marked_then_new_chat_gets_it():
    db, outbox = make_db(), Outbox()
    n = make_notifier(db, outbox)
    assert n.tick(now=T - timedelta(hours=2)) == 0
    db.register_chat(7)
    assert n.tick(now=T - timedelta(hours=2)) == 1
    assert outbox.sent[0][0] == 7


def test_each_chat_tracked_separately_and_extra_chat_included():
    db, outbox = make_db(), Outbox()
    db.register_chat(1)
    n = make_notifier(db, outbox, extra=[99, None])
    assert n.tick(now=T - timedelta(hours=2)) == 2
    assert sorted(c for c, _ in outbox.sent) == [1, 99]


def test_failed_send_is_retried_next_tick():
    db, outbox = make_db(), Outbox()
    db.register_chat(1)
    n = make_notifier(db, outbox)
    outbox.fail = True
    assert n.tick(now=T - timedelta(hours=2)) == 0
    outbox.fail = False
    assert n.tick(now=T - timedelta(hours=2)) == 1
    assert n.tick(now=T - timedelta(hours=2)) == 0


def test_upcoming_items_and_sample():
    db = make_db()
    n = make_notifier(db, Outbox())
    items = n.upcoming_items(now=T - timedelta(days=3))
    assert items == [("ตัวเลขการจ้างงาน NFP", "ศ. 4 ธ.ค. 20:30 น.")]
    assert n.upcoming_items(now=T - timedelta(days=20)) == []
    assert "ตัวอย่าง" in n.sample_text()
