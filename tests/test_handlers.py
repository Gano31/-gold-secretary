from bot.handlers import SecretaryBot, parse_number
from services.news_calendar import NewsNotifier
from tests.helpers import FakeProvider, Outbox, bar, make_db


def make_bot(price=3522.55, owner_id=None):
    db, provider, outbox = make_db(), FakeProvider(price), Outbox()
    notifier = NewsNotifier(db, [], outbox)
    bot = SecretaryBot(db, outbox, provider, notifier, owner_ids=[owner_id] if owner_id else [], near_default=2.0,
                       stale_after=60.0, max_alerts=3)
    return bot, db, provider, outbox


def test_parse_number():
    assert parse_number("3,500.50") == 3500.5
    assert parse_number("abc") is None
    assert parse_number("nan") is None and parse_number("inf") is None


def test_alert_below_price_is_down_side_and_above_is_up():
    bot, db, provider, outbox = make_bot(3522.55)
    reply = bot.handle_message(1, "/alert 3500 แนวรับ")
    assert "#1" in reply and "3,500.00" in reply and "แนวรับ" in reply
    bot.handle_message(1, "/alert 3600")
    sides = {a.level: a.side for a in db.active_alerts()}
    assert sides == {3500.0: "down", 3600.0: "up"}


def test_level_equal_to_price_rejected():
    bot, db, provider, outbox = make_bot(3522.55)
    reply = bot.handle_message(1, "/alert 3522.55")
    assert "เท่ากับราคาปัจจุบัน" in reply and db.active_alerts() == []


def test_bad_input_rejected():
    bot, db, provider, outbox = make_bot()
    for text in ("/alert", "/alert abc", "/alert -5", "/alert 0", "/alert 3500 near=abc", "/alert 3500 near=-1"):
        bot.handle_message(1, text)
    assert db.active_alerts() == []


def test_near_parameter_and_already_inside_skips_near():
    bot, db, provider, outbox = make_bot(3522.55)
    bot.handle_message(1, "/alert 3524 near=3")  # ห่าง 1.45
    bot.handle_message(1, "/alert 3600 near=0")
    bot.handle_message(1, "/alert 3500")
    a1, a2, a3 = db.active_alerts()
    assert (a1.near_dollars, a1.near_sent) == (3.0, True)
    assert (a2.near_dollars, a2.near_sent) == (0.0, False)
    assert (a3.near_dollars, a3.near_sent) == (2.0, False)


def test_alert_limit():
    bot, db, provider, outbox = make_bot()
    for lvl in (3500, 3490, 3480):
        bot.handle_message(1, f"/alert {lvl}")
    assert "สูงสุด 3" in bot.handle_message(1, "/alert 3470")
    assert db.count_active_alerts(1) == 3


def test_list_and_delete():
    bot, db, provider, outbox = make_bot()
    bot.handle_message(1, "/alert 3500 แนวรับ")
    assert "แนวรับ" in bot.handle_message(1, "/alerts")
    assert "ไม่พบ" in bot.handle_message(2, "/delete 1")
    assert "ลบแจ้งเตือน #1" in bot.handle_message(1, "/delete 1")
    assert "ยังไม่มี" in bot.handle_message(1, "/alerts")


def test_cannot_read_price_does_not_create_alert():
    bot, db, provider, outbox = make_bot()
    provider.fail = True
    assert "อ่านราคาจาก MT5 ไม่ได้" in bot.handle_message(1, "/alert 3500")
    assert db.active_alerts() == []


def test_stale_warning_on_alert():
    bot, db, provider, outbox = make_bot()
    provider.idle = 500.0
    assert "ราคานิ่ง" in bot.handle_message(1, "/alert 3500")


def test_owner_only():
    bot, db, provider, outbox = make_bot(owner_id=99)
    assert "เป็นส่วนตัว" in bot.handle_message(1, "/alert 3500")
    assert db.active_alerts() == []
    assert "#1" in bot.handle_message(99, "/alert 3500")


def test_price_today_news_stats_help():
    bot, db, provider, outbox = make_bot(3522.55)
    assert "3,522.55" in bot.handle_message(1, "/price")
    provider.idle = 500.0
    assert "ไม่มี tick ใหม่" in bot.handle_message(1, "/price")
    assert "ข้อมูลแท่งเทียน" in bot.handle_message(1, "/today")
    provider.bars = [bar(0, 3400, 3420, 3390, 3410), bar(1, 3410, 3440, 3400, 3430),
                     bar(2, 3430, 3460, 3420, 3450), bar(3, 3450, 3480, 3440, 3470)]
    assert "ขาขึ้น" in bot.handle_message(1, "/today")
    assert "ไม่มีข่าว" in bot.handle_message(1, "/news")
    assert "/alert" in bot.handle_message(1, "/start")
    assert 1 in db.chat_ids()
    assert "ไม่เข้าใจ" in bot.handle_message(1, "/nonsense")
    assert "ไม่เข้าใจ" in bot.handle_message(1, "สวัสดี")
    assert "ไม่เข้าใจ" in bot.handle_message(1, "/newssample")


def test_plain_alert_command_starts_button_workflow_not_usage():
    bot, db, provider, outbox = make_bot()
    reply = bot.handle_message(1, "/alert")
    assert "CREATE PRICE ALERT" in reply and "รอกรอกราคา" in reply
    assert reply.markup is not None and db.active_alerts() == []


def test_command_with_botname_suffix():
    bot, db, provider, outbox = make_bot()
    assert "#1" in bot.handle_message(1, "/alert@GoldBot 3500")


def test_handle_update_sends_reply_and_survives_errors():
    bot, db, provider, outbox = make_bot()
    bot.handle_update({"update_id": 1, "message": {"chat": {"id": 5}, "text": "/price"}})
    assert outbox.sent and outbox.sent[0][0] == 5
    bot.handle_update({"update_id": 2, "message": {"chat": {"id": 5}}})
    bot.handle_update({"update_id": 3})
    db.close()  # จำลอง DB พัง
    bot.handle_update({"update_id": 4, "message": {"chat": {"id": 5}, "text": "/alerts"}})
    assert "ข้อผิดพลาดภายใน" in outbox.sent[-1][1]


def test_multiple_owners():
    bot, db, provider, outbox = make_bot()
    bot.owner_ids = {99, 100}
    assert "#1" in bot.handle_message(99, "/alert 3500")
    assert "#2" in bot.handle_message(100, "/alert 3500")
    bot.handle_message(5, "/alert 3500")
    assert db.count_active_alerts(5) == 0
    db.close()


class FakeBls:

    def latest(self, kind, year):
        if kind == "NFP":
            return None
        return {"year": 2026, "month": 11, "actual": 2.7, "previous": 3.0}


def test_latest_shows_figures_and_handles_missing_source():
    bot, db, provider, outbox = make_bot()
    assert "ยังไม่ได้ตั้งค่า" in bot.handle_message(1, "/latest")
    bot.notifier.data_provider = FakeBls()
    reply = bot.handle_message(1, "/latest")
    assert "พ.ย. 2026" in reply and "2.7%" in reply and "3.0%" in reply
    assert "ดึงข้อมูลจาก BLS ไม่ได้" in reply
