from tests.helpers import add_alert, make_db


def test_add_list_delete_alert_scoped_by_chat():
    db = make_db()
    a = add_alert(db, 3500.0, 3490.0, chat_id=1, label="แนวรับ")
    b = add_alert(db, 3400.0, 3490.0, chat_id=2)
    assert [x.id for x in db.list_active_alerts(1)] == [a]
    assert db.count_active_alerts(2) == 1
    assert db.delete_alert(2, a) is False
    assert db.delete_alert(1, a) is True
    assert db.list_active_alerts(1) == [] and [x.id for x in db.active_alerts()] == [b]


def test_side_and_fired_state():
    db = make_db()
    up = add_alert(db, 3500.0, 3490.0)
    down = add_alert(db, 3480.0, 3490.0)
    assert db.get_alert(up).side == "up" and db.get_alert(down).side == "down"
    db.mark_fired(up, 3500.5, now=10.0)
    assert db.get_alert(up).status == "fired"
    assert up not in [a.id for a in db.active_alerts()]


def test_chat_registration_and_news_sent_per_chat():
    db = make_db()
    db.register_chat(5)
    db.register_chat(5)
    assert db.chat_ids() == [5]
    assert not db.news_was_sent("e1", "soon", 5)
    db.mark_news_sent("e1", "soon", 5)
    db.mark_news_sent("e1", "soon", 5)
    assert db.news_was_sent("e1", "soon", 5)
    assert not db.news_was_sent("e1", "soon", 6)
    assert not db.news_was_sent("e1", "day_before", 5)


def test_metric_summary():
    db = make_db()
    db.add_metric("x", 10, now=100.0)
    db.add_metric("x", 30, now=200.0)
    db.add_metric("x", 99, now=1.0)
    s = db.metric_summary(since=50.0)
    assert s["x"]["count"] == 2 and s["x"]["avg"] == 20.0 and s["x"]["max"] == 30.0
