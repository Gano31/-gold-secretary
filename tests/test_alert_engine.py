from services.alert_engine import AlertEngine
from tests.helpers import Clock, FakeProvider, Outbox, add_alert, make_db, new_db_path
from storage.db import Database


def make_engine(db, provider, outbox, clock):
    return AlertEngine(db, provider, outbox, stale_after=60.0, poll_seconds=1.0,
                       reconnect_seconds=10.0, now=clock, mono=clock)


def setup(price=3490.0):
    db, provider, outbox, clock = make_db(), FakeProvider(price), Outbox(), Clock()
    return db, provider, outbox, clock, make_engine(db, provider, outbox, clock)


def test_price_jump_across_level_is_detected():
    """ราคากระโดดข้ามระดับก็ต้องจับได้"""
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    engine.check_once()
    assert outbox.sent == []
    provider.price = 3520.0
    engine.check_once()
    assert len(outbox.sent) == 1 and "3,500.00" in outbox.texts()[0]
    assert db.active_alerts() == []


def test_price_jump_down_is_detected():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3480.0, 3490.0)
    provider.price = 3470.0
    engine.check_once()
    assert len(outbox.sent) == 1


def test_exact_touch_fires():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    provider.price = 3500.0
    engine.check_once()
    assert len(outbox.sent) == 1


def test_no_duplicate_alert_when_price_oscillates():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    for p in (3501.0, 3499.0, 3501.0, 3498.0, 3502.0):
        provider.price = p
        engine.check_once()
    assert len(outbox.sent) == 1


def test_alert_survives_restart_and_not_refired():
    """รีสตาร์ทแล้วไม่หายและไม่ยิงซ้ำ"""
    path = new_db_path()
    db1 = Database(path)
    add_alert(db1, 3500.0, 3490.0)
    db1.close()

    db2, provider, outbox, clock = Database(path), FakeProvider(3510.0), Outbox(), Clock()
    make_engine(db2, provider, outbox, clock).check_once()
    assert len(outbox.sent) == 1
    db2.close()

    db3, outbox3 = Database(path), Outbox()
    engine3 = make_engine(db3, FakeProvider(3510.0), outbox3, Clock())
    engine3.check_once()
    engine3.check_once()
    assert outbox3.sent == []


def test_near_alert_fires_once_then_hit():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0, near=2.0)
    provider.price = 3497.0
    engine.check_once()
    assert outbox.sent == []
    provider.price = 3498.5
    engine.check_once()
    assert len(outbox.sent) == 1 and "ใกล้ถึง" in outbox.texts()[0]
    provider.price = 3499.0  # ไม่เตือน near ซ้ำ
    engine.check_once()
    assert len(outbox.sent) == 1
    provider.price = 3501.0
    engine.check_once()
    assert len(outbox.sent) == 2 and "ถึงระดับ" in outbox.texts()[1]
    assert db.active_alerts() == []


def test_near_disabled_when_zero():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0, near=0.0)
    provider.price = 3499.9
    engine.check_once()
    assert outbox.sent == []


def test_stale_price_notifies_once_and_recovers():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    engine.check_once()
    provider.idle = 120.0
    engine.check_once()
    engine.check_once()
    assert len(outbox.sent) == 1 and "หยุดอัปเดต" in outbox.texts()[0]
    provider.idle = 0.0
    engine.check_once()
    assert len(outbox.sent) == 2 and "กลับมา" in outbox.texts()[1]
    engine.check_once()
    assert len(outbox.sent) == 2


def test_alerts_not_evaluated_while_stale():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    provider.price = 3600.0
    provider.idle = 120.0
    engine.check_once()
    assert all("ถึงระดับ" not in t for t in outbox.texts())
    provider.idle = 0.0  # ข้ามระดับไปตอนราคานิ่ง ต้องยิง
    engine.check_once()
    assert any("ถึงระดับ" in t for t in outbox.texts())


def test_mt5_outage_notifies_once_and_throttles_reconnect():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    provider.fail = True
    provider.connect_ok = False
    engine.check_once()
    assert len(outbox.sent) == 1 and "ติดต่อ MT5 ไม่ได้" in outbox.texts()[0]
    engine.check_once()  # ล้มเหลว
    assert provider.connect_calls == 1
    clock.advance(5)
    engine.check_once()  # ยังไม่ครบ 10 วิ
    assert provider.connect_calls == 1
    clock.advance(6)
    engine.check_once()
    assert provider.connect_calls == 2
    assert len(outbox.sent) == 1
    provider.connect_ok = True
    clock.advance(11)
    engine.check_once()
    assert len(outbox.sent) == 2 and "กลับมา" in outbox.texts()[1]


def test_no_outage_message_without_active_alerts():
    db, provider, outbox, clock, engine = setup(3490.0)
    provider.fail = True
    engine.check_once()
    assert outbox.sent == []


def test_failed_send_is_retried_not_lost():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    provider.price = 3510.0
    outbox.fail = True
    engine.check_once()
    assert len(db.active_alerts()) == 1
    engine.check_once()  # ยังไม่ครบ 5 วิ
    outbox.fail = False
    clock.advance(6)
    engine.check_once()
    assert len(outbox.sent) == 1 and db.active_alerts() == []
    engine.check_once()
    assert len(outbox.sent) == 1


def test_other_chats_get_their_own_alerts():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0, chat_id=1)
    add_alert(db, 3500.0, 3490.0, chat_id=2)
    provider.price = 3510.0
    engine.check_once()
    assert sorted(c for c, _ in outbox.sent) == [1, 2]


def test_metrics_recorded_on_fire():
    db, provider, outbox, clock, engine = setup(3490.0)
    add_alert(db, 3500.0, 3490.0)
    provider.price = 3510.0
    engine.check_once()
    summary = db.metric_summary(0)
    assert summary["alert_fired"]["count"] == 1
    assert "alert_latency_ms" in summary
