from bot import keyboards
from tests.helpers import make_bot

ADMIN, USER = 99, 5


def start(bot, chat_id=USER, name="Somchai"):
    bot.handle_update({"message": {"chat": {"id": chat_id}, "from": {"first_name": name}, "text": "/start"}})


def test_start_sends_one_request_to_admin():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    start(bot)
    requests = tg.texts(ADMIN)
    assert len(requests) == 1 and "Somchai" in requests[0]
    assert "รอแอดมิน" in tg.texts(USER)[-1]
    assert USER not in db.chat_ids()
    bot.handle_message(USER, "/alert 3500")
    assert db.count_active_alerts(USER) == 0


def test_approve_then_use():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    reply = bot.handle_callback(ADMIN, f"g:adm:ok:{USER}")
    assert "อนุมัติ" in reply
    assert "ได้รับอนุมัติ" in tg.texts(USER)[-1]
    assert "#1" in bot.handle_message(USER, "/alert 3500")
    assert USER in db.chat_ids()


def test_reject_blocks_without_notifying_again():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    bot.handle_callback(ADMIN, f"g:adm:no:{USER}")
    start(bot)
    assert len(tg.texts(ADMIN)) == 1
    assert "ไม่ได้รับสิทธิ์" in tg.texts(USER)[-1]


def test_revoke_removes_alerts_and_news():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    bot.handle_callback(ADMIN, f"g:adm:ok:{USER}")
    bot.handle_message(USER, "/alert 3500")
    bot.handle_callback(ADMIN, f"g:adm:rm:{USER}")
    assert db.active_alerts() == [] and USER not in db.chat_ids()
    bot.handle_message(USER, "/alert 3500")
    assert db.active_alerts() == []


def test_old_reject_button_does_not_revoke():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    bot.handle_callback(ADMIN, f"g:adm:ok:{USER}")
    assert "ตัดสินไปแล้ว" in bot.handle_callback(ADMIN, f"g:adm:no:{USER}").toast
    assert bot.is_allowed(USER)


def test_only_admin_can_manage():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    start(bot)
    bot.handle_callback(ADMIN, f"g:adm:ok:{USER}")
    start(bot, 6, "Other")
    assert "เฉพาะแอดมิน" in bot.handle_callback(USER, "g:adm:ok:6").toast
    assert not bot.is_allowed(6)
    assert "ไม่เข้าใจ" in bot.handle_message(USER, "/users")


def test_user_list_is_paged():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    for chat_id in range(1000, 1120):
        db.add_access_request(chat_id, f"<u{chat_id}>")
    reply = bot.handle_message(ADMIN, "/users")
    assert "รออนุมัติ 120" in reply and "<u" not in reply and len(reply) < 4000
    buttons = keyboards.all_callback_data(reply.markup)
    assert len(buttons) <= 10 and "g:adm:list:1" in buttons


def test_startup_drops_unapproved_news_recipients():
    bot, db, provider, tg = make_bot(owner_id=ADMIN)
    for chat_id in (ADMIN, USER, 6):
        db.register_chat(chat_id)
    db.add_access_request(USER, "a")
    db.set_user_status(USER, "approved")
    db.keep_chats([ADMIN])
    assert db.chat_ids() == [USER, ADMIN]
