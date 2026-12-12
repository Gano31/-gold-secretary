from storage.db import Database
from tests.helpers import Clock, fid_of, find_cb, flow_cb, make_bot


def start(bot, chat=1):
    reply = bot.handle_message(chat, "/alert")
    return reply, fid_of(reply)


def to_review(bot, chat=1, price="3500", near="3", label=None):
    reply, fid = start(bot, chat)
    reply = bot.handle_message(chat, price)
    if label:
        bot.handle_callback(chat, flow_cb(fid, "name"))
        reply = bot.handle_message(chat, label)
    else:
        reply = bot.handle_callback(chat, flow_cb(fid, "skipname"))
    reply = bot.handle_callback(chat, flow_cb(fid, "near", near))
    return reply, fid


def test_full_workflow_skip_name_saves_only_after_confirm():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = start(bot)
    assert "รอกรอกราคา" in reply and "3,522.55" in reply
    reply = bot.handle_message(1, "3,500")
    assert "ตั้งชื่อรายการแจ้งเตือน" in reply and "3,500.00 USD" in reply
    reply = bot.handle_callback(1, flow_cb(fid, "skipname"))
    assert reply.edit and "เลือกระยะการแจ้งเตือน" in reply
    reply = bot.handle_callback(1, flow_cb(fid, "near", "3"))
    assert "REVIEW ALERT" in reply and "3,500.00 USD" in reply and "3.00 USD" in reply
    assert db.active_alerts() == []
    reply = bot.handle_callback(1, find_cb(reply, "ok"))
    assert reply.edit and "ALERT CREATED" in reply and "ACTIVE" in reply
    (a,) = db.active_alerts()
    assert (a.chat_id, a.level, a.side, a.near_dollars, a.label) == (1, 3500.0, "down", 3.0, "")


def test_named_alert_and_buttons_after_creation():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot, price="3600", near="0", label="แนวต้าน")
    assert "แนวต้าน" in reply
    reply = bot.handle_callback(1, find_cb(reply, "ok"))
    (a,) = db.active_alerts()
    assert (a.level, a.side, a.near_dollars, a.label) == (3600.0, "up", 0.0, "แนวต้าน")
    from bot.keyboards import all_callback_data
    assert set(all_callback_data(reply.markup)) == {"g:alerts", "g:alert:new"}


def test_near_choices_default_and_custom():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot, price="3500", near="2")
    bot.handle_callback(1, find_cb(reply, "ok"))
    reply, fid = start(bot)
    bot.handle_message(1, "3400")
    bot.handle_callback(1, flow_cb(fid, "skipname"))
    reply = bot.handle_callback(1, flow_cb(fid, "nearcustom"))
    assert "รอกรอกค่า NEAR" in reply
    for bad in ("abc", "-1", "1001", "nan"):
        assert "ค่า NEAR ไม่ถูกต้อง" in bot.handle_message(1, bad)
    reply = bot.handle_message(1, "1.5")
    assert "1.50 USD" in reply
    bot.handle_callback(1, find_cb(reply, "ok"))
    assert [a.near_dollars for a in db.active_alerts()] == [2.0, 1.5]


def test_invalid_price_keeps_waiting_then_accepts():
    bot, db, provider, tg = make_bot()
    reply, fid = start(bot)
    for bad in ("abc", "-5", "0", "nan", "inf", "100000", "3 500"):
        reply = bot.handle_message(1, bad)
        assert "ราคาไม่ถูกต้อง" in reply and fid_of(reply) == fid
    assert "ตั้งชื่อรายการแจ้งเตือน" in bot.handle_message(1, "3500.50")


def test_bad_names_rejected_and_html_escaped():
    bot, db, provider, tg = make_bot()
    reply, fid = start(bot)
    bot.handle_message(1, "3500")
    bot.handle_callback(1, flow_cb(fid, "name"))
    assert "ยาวเกิน 40" in bot.handle_message(1, "ก" * 41)
    reply = bot.handle_message(1, "<b>แนว</b> & รับ")
    reply = bot.handle_callback(1, flow_cb(fid, "near", "2"))
    assert "&lt;b&gt;แนว&lt;/b&gt; &amp; รับ" in reply and "<b>แนว</b>" not in reply


def test_edit_every_field_before_confirm():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot, price="3500", near="3", label="เดิม")
    reply = bot.handle_callback(1, find_cb(reply, "edit"))
    assert "เลือกข้อมูลที่ต้องการแก้ไข" in reply
    bot.handle_callback(1, flow_cb(fid, "editprice"))
    reply = bot.handle_message(1, "3600")
    assert "REVIEW ALERT" in reply and "3,600.00 USD" in reply
    bot.handle_callback(1, flow_cb(fid, "edit"))
    reply = bot.handle_callback(1, flow_cb(fid, "editname"))
    assert "ตั้งชื่อรายการแจ้งเตือน" in reply
    bot.handle_callback(1, flow_cb(fid, "name"))
    reply = bot.handle_message(1, "ใหม่")
    assert "ใหม่" in reply and "REVIEW ALERT" in reply
    bot.handle_callback(1, flow_cb(fid, "edit"))
    bot.handle_callback(1, flow_cb(fid, "editnear"))
    reply = bot.handle_callback(1, flow_cb(fid, "near", "5"))
    assert "5.00 USD" in reply
    bot.handle_callback(1, flow_cb(fid, "edit"))
    reply = bot.handle_callback(1, flow_cb(fid, "back"))
    assert "REVIEW ALERT" in reply
    bot.handle_callback(1, flow_cb(fid, "ok"))
    (a,) = db.active_alerts()
    assert (a.level, a.near_dollars, a.label) == (3600.0, 5.0, "ใหม่")


def test_edit_name_can_clear_it():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot, label="มีชื่อ")
    bot.handle_callback(1, flow_cb(fid, "edit"))
    bot.handle_callback(1, flow_cb(fid, "editname"))
    reply = bot.handle_callback(1, flow_cb(fid, "skipname"))
    assert "REVIEW ALERT" in reply and "มีชื่อ" not in reply


def test_cancel_at_every_step_saves_nothing_and_old_buttons_expire():
    bot, db, provider, tg = make_bot()
    steps = []
    reply, fid = start(bot)
    steps.append(reply)
    steps.append(bot.handle_message(1, "3500"))
    steps.append(bot.handle_callback(1, flow_cb(fid, "skipname")))
    steps.append(bot.handle_callback(1, flow_cb(fid, "near", "2")))
    cancel = bot.handle_callback(1, flow_cb(fid, "cancel"))
    assert cancel.edit and "CANCELLED" in cancel and db.active_alerts() == []
    late = bot.handle_callback(1, find_cb(steps[-1], "ok"))
    assert late.edit and "หมดอายุ" in late and db.active_alerts() == []
    assert "ไม่เข้าใจ" in bot.handle_message(1, "3500")


def test_cancel_command_and_nothing_to_cancel():
    bot, db, provider, tg = make_bot()
    assert "ไม่มีการตั้งค่าที่กำลังทำอยู่" in bot.handle_message(1, "/cancel")
    start(bot)
    assert "CANCELLED" in bot.handle_message(1, "/cancel")
    assert "ไม่มีการตั้งค่าที่กำลังทำอยู่" in bot.handle_message(1, "/cancel")


def test_double_confirm_creates_only_one_alert():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot)
    first = bot.handle_callback(1, flow_cb(fid, "ok"))
    second = bot.handle_callback(1, flow_cb(fid, "ok"))
    assert "ALERT CREATED" in first and len(second) == 0 and "บันทึกแจ้งเตือน #1 ไปแล้ว" in second.toast
    assert db.count_active_alerts(1) == 1


def test_new_command_midway_abandons_flow():
    bot, db, provider, tg = make_bot()
    reply, fid = start(bot)
    bot.handle_message(1, "3500")
    assert "GOLD PRICE" in bot.handle_message(1, "/price")
    assert "ไม่เข้าใจ" in bot.handle_message(1, "3600")
    assert "หมดอายุ" in bot.handle_callback(1, flow_cb(fid, "skipname"))


def test_restarting_alert_replaces_flow_and_old_buttons_expire():
    bot, db, provider, tg = make_bot()
    _, old = start(bot)
    _, new = start(bot)
    assert old != new
    assert "หมดอายุ" in bot.handle_callback(1, flow_cb(old, "cancel"))
    assert "ราคาไม่ถูกต้อง" in bot.handle_message(1, "abc")
    assert "ตั้งชื่อรายการแจ้งเตือน" in bot.handle_message(1, "3500")


def test_wrong_step_button_is_ignored_with_toast():
    bot, db, provider, tg = make_bot()
    reply, fid = to_review(bot)
    stale = bot.handle_callback(1, flow_cb(fid, "near", "5"))
    assert len(stale) == 0 and "ผ่านไปแล้ว" in stale.toast
    assert bot.flows.get(1).near == 3.0


def test_typing_during_button_step_shows_hint_with_same_buttons():
    bot, db, provider, tg = make_bot()
    reply, fid = start(bot)
    bot.handle_message(1, "3500")
    reply = bot.handle_message(1, "แนวรับ")
    assert "กรุณาเลือกจากปุ่ม" in reply and fid_of(reply) == fid


def test_users_cannot_touch_each_others_workflow():
    bot, db, provider, tg = make_bot(3522.55, max_alerts=5)
    _, fid1 = start(bot, chat=1)
    _, fid2 = start(bot, chat=2)
    bot.handle_message(1, "3500")
    bot.handle_message(2, "3700")
    intruder = bot.handle_callback(2, flow_cb(fid1, "cancel"))
    assert "หมดอายุ" in intruder and bot.flows.get(1) is not None and bot.flows.get(1).price == 3500.0
    for chat, fid, near in ((1, fid1, "2"), (2, fid2, "5")):
        bot.handle_callback(chat, flow_cb(fid, "skipname"))
        bot.handle_callback(chat, flow_cb(fid, "near", near))
        bot.handle_callback(chat, flow_cb(fid, "ok"))
    got = {(a.chat_id, a.level, a.near_dollars) for a in db.active_alerts()}
    assert got == {(1, 3500.0, 2.0), (2, 3700.0, 5.0)}


def test_flow_expires_after_inactivity_but_activity_extends_it():
    clock = Clock()
    bot, db, provider, tg = make_bot(clock=clock)
    reply, fid = start(bot)
    clock.advance(500)
    bot.handle_message(1, "3500")
    clock.advance(500)
    assert bot.flows.get(1) is not None
    clock.advance(601)
    assert bot.flows.get(1) is None
    assert "หมดอายุ" in bot.handle_callback(1, flow_cb(fid, "skipname"))
    assert "ไม่เข้าใจ" in bot.handle_message(1, "3500")


def test_confirm_failure_keeps_data_and_retry_works():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot)
    provider.fail = True
    failed = bot.handle_callback(1, flow_cb(fid, "ok"))
    assert failed.edit and "อ่านราคาจาก MT5 ไม่ได้" in failed and "3,500.00 USD" in failed
    assert db.active_alerts() == [] and find_cb(failed, "ok")
    provider.fail = False
    assert "ALERT CREATED" in bot.handle_callback(1, find_cb(failed, "ok"))
    assert db.count_active_alerts(1) == 1


def test_confirm_with_price_equal_to_market_is_rejected_then_editable():
    bot, db, provider, tg = make_bot(3500.0)
    reply, fid = to_review(bot, price="3500.5")
    provider.price = 3500.5
    failed = bot.handle_callback(1, flow_cb(fid, "ok"))
    assert "เท่ากับราคาปัจจุบัน" in failed and db.active_alerts() == []
    bot.handle_callback(1, flow_cb(fid, "edit"))
    bot.handle_callback(1, flow_cb(fid, "editprice"))
    reply = bot.handle_message(1, "3600")
    assert "3,600.00 USD" in reply


def test_database_error_on_confirm_restores_flow():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot)
    real = db.add_alert
    db.add_alert = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk"))
    failed = bot.handle_callback(1, flow_cb(fid, "ok"))
    assert "ไม่สามารถบันทึกแจ้งเตือนได้" in failed and db.active_alerts() == []
    db.add_alert = real
    assert "ALERT CREATED" in bot.handle_callback(1, flow_cb(fid, "ok"))


def test_alert_limit_blocks_start_and_confirm():
    bot, db, provider, tg = make_bot(3522.55, max_alerts=2)
    reply, fid = to_review(bot)
    for lvl in (3400.0, 3300.0):
        db.add_alert(1, lvl, "down", 0.0, "", 3522.55)
    failed = bot.handle_callback(1, flow_cb(fid, "ok"))
    assert "สูงสุด 2" in failed and db.count_active_alerts(1) == 2
    assert bot.flows.get(1) is not None
    assert "สูงสุด 2" in bot.handle_message(1, "/alert")


def test_flow_state_survives_nothing_in_db_between_users_restart():
    bot, db, provider, tg = make_bot(3522.55)
    reply, fid = to_review(bot)
    bot.handle_callback(1, flow_cb(fid, "ok"))
    bot2, _, _, _ = make_bot(3522.55)
    assert bot2.flows.get(1) is None and db.count_active_alerts(1) == 1
