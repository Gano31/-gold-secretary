# ตัวจำลองสำหรับเทสต์
import os
import tempfile

from data.provider import Bar, ProviderError, Tick
from storage.db import Database


class FakeProvider:

    def __init__(self, price=3500.0):
        self.price = price
        self.idle = 0.0
        self.fail = False  # จำลอง MT5 หลุด
        self.connect_ok = True
        self.connect_calls = 0
        self.bars = []
        self._msc = 0

    def get_tick(self):
        if self.fail:
            raise ProviderError("MT5 ไม่ตอบสนอง")
        self._msc += 1
        return Tick("XAUUSD", self.price, self.price + 0.3, self._msc)

    def seconds_since_new_tick(self):
        return self.idle

    def connect(self):
        self.connect_calls += 1
        if not self.connect_ok:
            raise ProviderError("เชื่อมต่อไม่ได้")
        self.fail = False

    def shutdown(self):
        pass

    def get_daily_bars(self, count):
        if self.fail:
            raise ProviderError("MT5 ไม่ตอบสนอง")
        return self.bars[-count:]


class Clock:

    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


class Outbox:
    """แทน Telegram"""

    def __init__(self):
        self.sent = []
        self.markups = []
        self.fail = False

    def __call__(self, chat_id, text, reply_markup=None, parse_mode=None):
        if self.fail:
            raise RuntimeError("ส่งไม่สำเร็จ (จำลอง)")
        self.sent.append((chat_id, text))
        self.markups.append(reply_markup)

    def texts(self, chat_id=None):
        return [t for c, t in self.sent if chat_id is None or c == chat_id]


class Telegram(Outbox):

    def __init__(self):
        super().__init__()
        self.edits = []  # (chat_id, message_id, text, markup)
        self.answers = []  # (callback_id, text, show_alert)
        self.edit_result = True
        self.edit_error = None

    def edit(self, chat_id, message_id, text, reply_markup=None, parse_mode=None):
        if self.edit_error:
            raise self.edit_error
        self.edits.append((chat_id, message_id, text, reply_markup))
        return self.edit_result

    def answer(self, callback_id, text=None, show_alert=False):
        self.answers.append((callback_id, text, show_alert))


def new_db_path():
    return os.path.join(tempfile.mkdtemp(), "test.db")


def make_db():
    return Database(new_db_path())


def add_alert(db, level, created_price, near=0.0, chat_id=1, label="", near_sent=False):
    side = "up" if level > created_price else "down"
    return db.add_alert(chat_id, level, side, near, label, created_price, now=0.0, near_sent=near_sent)


def bar(i, o, h, l, c):
    return Bar(open_time=i, open=o, high=h, low=l, close=c)


def make_bot(price=3522.55, owner_id=None, max_alerts=3, near_default=2.0, events=(), clock=None):
    from bot.handlers import SecretaryBot
    from services.news_calendar import NewsNotifier
    db, provider, tg = make_db(), FakeProvider(price), Telegram()
    notifier = NewsNotifier(db, list(events), tg, clock=clock) if clock else NewsNotifier(db, list(events), tg)
    kwargs = {"now": clock} if clock else {}
    bot = SecretaryBot(db, tg, provider, notifier, owner_ids=[owner_id] if owner_id else [], near_default=near_default,
                       stale_after=60.0, max_alerts=max_alerts, edit=tg.edit, answer=tg.answer, **kwargs)
    return bot, db, provider, tg


def find_cb(reply, action):
    """เช่น 'ok', 'near:3'"""
    for row in reply.markup["inline_keyboard"]:
        for button in row:
            data = button["callback_data"]
            parts = data.split(":")
            if parts[:2] == ["g", "af"]:
                key = parts[2] + (":" + parts[4] if len(parts) > 4 else "")
                if key == action or parts[2] == action:
                    return data
    raise AssertionError(f"ไม่พบปุ่ม {action} ใน {[b['callback_data'] for r in reply.markup['inline_keyboard'] for b in r]}")


def flow_cb(fid, action, value=None):
    return f"g:af:{action}:{fid}" + (f":{value}" if value is not None else "")


def fid_of(reply):
    for row in reply.markup["inline_keyboard"]:
        for button in row:
            parts = button["callback_data"].split(":")
            if parts[:2] == ["g", "af"]:
                return parts[3]
    raise AssertionError("ไม่พบ flow id")
