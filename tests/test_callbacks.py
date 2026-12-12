from datetime import datetime, timedelta, timezone

from bot import keyboards
from bot.telegram_api import TelegramError
from services.news_calendar import Event
from tests.helpers import add_alert, bar, make_bot

NOW = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)
EVENTS = [Event(f"e{i}", "CPI", f"ข่าวที่ {i}", NOW + timedelta(days=i)) for i in (1, 2, 3)]


def test_price_refresh_edits_in_place_and_cross_links_send_new_messages():
    bot, db, provider, tg = make_bot(3786.31)
    refresh = bot.handle_callback(1, "g:price:r")
    assert refresh.edit and "LIVE" in refresh and "3,786.31" in refresh and "SPREAD" in refresh
    assert not bot.handle_callback(1, "g:price").edit
    provider.idle = 500.0
    stale = bot.handle_callback(1, "g:price:r")
    assert "LIVE" not in stale and "STALE" in stale and "ไม่ใช่ราคาสด" in stale
    provider.fail = True
    err = bot.handle_callback(1, "g:price:r")
    assert "CONNECTION ERROR" in err and "g:price:r" in keyboards.all_callback_data(err.markup)


def test_today_buttons_and_errors():
    bot, db, provider, tg = make_bot()
    assert "ข้อมูลแท่งเทียน" in bot.handle_callback(1, "g:today:r")
    provider.bars = [bar(0, 3400, 3420, 3390, 3410), bar(1, 3410, 3440, 3400, 3430),
                     bar(2, 3430, 3460, 3420, 3450), bar(3, 3450, 3480, 3440, 3470)]
    page = bot.handle_callback(1, "g:today:r")
    assert page.edit and "DAILY GOLD REPORT" in page and "UPTREND" in page and "ไม่ใช่สัญญาณซื้อขาย" in page
    provider.fail = True
    assert "CONNECTION ERROR" in bot.handle_callback(1, "g:today:r")


def test_news_one_at_a_time_paging_wraps_and_all_view():
    bot, db, provider, tg = make_bot(events=EVENTS, clock=lambda: NOW.timestamp())
    bot.notifier._clock = lambda: NOW
    first = bot.handle_callback(1, "g:news")
    assert not first.edit and "ข่าวที่ 1" in first and "ข่าวที่ 1/3" in first
    assert "g:news:r:1" in keyboards.all_callback_data(first.markup)
    second = bot.handle_callback(1, "g:news:r:1")
    assert second.edit and "2/3" in second
    wrapped = bot.handle_callback(1, "g:news:r:0")
    assert "1/3" in wrapped
    assert "g:news:r:0" in keyboards.all_callback_data(bot.handle_callback(1, "g:news:r:2").markup)
    allv = bot.handle_callback(1, "g:newsall")
    assert all(f"ข่าวที่ {i}" in allv for i in (1, 2, 3))
    assert "ไม่มีข่าว" in make_bot()[0].handle_callback(1, "g:news")


def test_alert_list_buttons_scoped_to_own_alerts():
    bot, db, provider, tg = make_bot(3522.55)
    add_alert(db, 3500.0, 3522.55, chat_id=1, label="ของฉัน")
    add_alert(db, 3400.0, 3522.55, chat_id=2, label="ของคนอื่น")
    page = bot.handle_callback(1, "g:alerts:r")
    assert page.edit and "ของฉัน" in page and "ของคนอื่น" not in page and "ห่าง" in page
    assert "ยังไม่มี" in bot.handle_callback(3, "g:alerts")


def test_delete_requires_confirmation_and_cannot_touch_other_chats():
    bot, db, provider, tg = make_bot(3522.55)
    mine = add_alert(db, 3500.0, 3522.55, chat_id=1, label="แนวรับ")
    theirs = add_alert(db, 3400.0, 3522.55, chat_id=2)
    menu = bot.handle_callback(1, "g:del:menu")
    data = keyboards.all_callback_data(menu.markup)
    assert f"g:del:ask:{mine}" in data and f"g:del:ask:{theirs}" not in data
    ask = bot.handle_callback(1, f"g:del:ask:{mine}")
    assert "ALERT #1" in ask and "แนวรับ" in ask and "ไม่ส่งการแจ้งเตือนอีก" in ask
    assert db.count_active_alerts(1) == 1
    assert "ไม่พบ" in bot.handle_callback(1, f"g:del:ask:{theirs}")
    assert "ไม่พบ" in bot.handle_callback(1, f"g:del:yes:{theirs}")
    assert db.count_active_alerts(2) == 1
    done = bot.handle_callback(1, f"g:del:yes:{mine}")
    assert "ลบแจ้งเตือน #1" in done and db.count_active_alerts(1) == 0
    assert "ไม่พบ" in bot.handle_callback(1, f"g:del:yes:{mine}")
    assert "ยังไม่มี" in bot.handle_callback(1, "g:del:menu")


def test_legacy_delete_still_immediate_and_plain_delete_opens_menu():
    bot, db, provider, tg = make_bot(3522.55)
    add_alert(db, 3500.0, 3522.55, chat_id=1)
    assert "DELETE ALERT" in bot.handle_message(1, "/delete") and db.count_active_alerts(1) == 1
    assert "ลบแจ้งเตือน #1" in bot.handle_message(1, "/delete 1") and db.count_active_alerts(1) == 0
    assert "ใช้แบบนี้" in bot.handle_message(1, "/delete abc")


def test_owner_only_callbacks_still_blocked_for_others():
    bot, db, provider, tg = make_bot(owner_id=99)
    blocked = bot.handle_callback(1, "g:price")
    assert len(blocked) == 0 and blocked.toast_alert and db.chat_ids() == []
    assert "GOLD PRICE" in bot.handle_callback(99, "g:price")


def test_unknown_or_malformed_callbacks_are_safe():
    bot, db, provider, tg = make_bot()
    for data in ("", "x", "x:y", "g", "g:nope", "g:news:r:abc", "g:del:ask:abc", "g:del:yes", "g:alert:other", "g:af"):
        r = bot.handle_callback(1, data)
        assert r.toast and (len(r) == 0 or "หมดอายุ" in r), data


def test_every_button_in_every_keyboard_is_wired_and_fits_64_bytes():
    sample = [keyboards.main_menu(), keyboards.price(), keyboards.today(), keyboards.news(0, 3),
              keyboards.news_empty(), keyboards.news_all(), keyboards.alerts(True), keyboards.alerts(False),
              keyboards.howto(), keyboards.menu_only(), keyboards.after_create(), keyboards.after_delete(),
              keyboards.triggered(), keyboards.near_notice(), keyboards.feed_issue(), keyboards.feed_recovered(),
              keyboards.expired(), keyboards.after_cancel(), keyboards.manage_only(), keyboards.alert_usage(),
              keyboards.delete_confirm(1), keyboards.delete_menu([(1, "x")]), keyboards.retry(keyboards.PRICE_R)]
    bot, db, provider, tg = make_bot(3522.55)
    for markup in sample:
        for data in keyboards.all_callback_data(markup):
            assert len(data.encode()) <= 64
            reply = bot.handle_callback(1, data)
            assert "ไม่รองรับ" not in (reply.toast or ""), data
    for markup in (keyboards.flow_cancel("ab12"), keyboards.flow_name("ab12"), keyboards.flow_near("ab12", 2.0),
                   keyboards.flow_review("ab12"), keyboards.flow_edit("ab12")):
        assert all(len(d.encode()) <= 64 for d in keyboards.all_callback_data(markup))


def test_handle_update_callback_edits_message_and_answers():
    bot, db, provider, tg = make_bot(3786.31)
    cq = {"id": "c1", "data": "g:price:r", "message": {"message_id": 77, "chat": {"id": 5}}}
    bot.handle_update({"update_id": 1, "callback_query": cq})
    assert tg.edits and tg.edits[0][:2] == (5, 77) and tg.sent == [] and tg.answers == [("c1", None, False)]
    bot.handle_update({"update_id": 2, "callback_query": {**cq, "id": "c2", "data": "g:price"}})
    assert len(tg.sent) == 1 and tg.answers[-1][0] == "c2"


def test_edit_not_modified_and_edit_failure_are_handled():
    bot, db, provider, tg = make_bot()
    cq = {"id": "c1", "data": "g:price:r", "message": {"message_id": 7, "chat": {"id": 5}}}
    tg.edit_result = False
    bot.handle_update({"update_id": 1, "callback_query": cq})
    assert tg.answers[-1][1] == "ข้อมูลยังเหมือนเดิม"
    tg.edit_error = TelegramError("message to edit not found")
    bot.handle_update({"update_id": 2, "callback_query": {**cq, "id": "c2"}})
    assert len(tg.sent) == 1 and tg.answers[-1][0] == "c2"


def test_callback_without_message_or_with_crash_still_answers():
    bot, db, provider, tg = make_bot()
    bot.handle_update({"update_id": 1, "callback_query": {"id": "c1", "data": "g:price"}})
    assert tg.answers[-1][0] == "c1" and tg.sent == []
    db.close()
    bot.handle_update({"update_id": 2, "callback_query": {"id": "c2", "data": "g:alerts",
                                                          "message": {"message_id": 1, "chat": {"id": 5}}}})
    assert tg.answers[-1][0] == "c2" and tg.answers[-1][2] is True
