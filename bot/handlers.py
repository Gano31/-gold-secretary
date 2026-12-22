# รับคำสั่งและปุ่มจาก Telegram คืนเป็น Reply ให้ handle_update ส่งต่อ
import logging
import math
import time
from datetime import datetime, timedelta, timezone

from bot import keyboards, messages
from bot.access import AccessMixin
from bot.alert_flow import (STEP_EDIT, STEP_NAME_CHOICE, STEP_NAME_TEXT, STEP_NEAR_CHOICE, STEP_NEAR_TEXT,
                            STEP_PRICE, STEP_REVIEW, TEXT_STEPS, FlowStore)
from bot.reply import Reply
from bot.telegram_api import TelegramError
from data import daily
from data.provider import ProviderError

log = logging.getLogger(__name__)

MAX_LEVEL = 100000
MAX_NEAR = 1000
MAX_LABEL = 40


def parse_number(text):
    """รับตัวเลขที่มีลูกน้ำได้ ถ้าแปลงไม่ได้คืน None"""
    try:
        value = float(text.replace(",", ""))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


class _Rejected(Exception):

    def __init__(self, text):
        super().__init__(text)
        self.text = text


class SecretaryBot(AccessMixin):
    def __init__(self, db, send, provider, notifier, *, owner_ids=(), symbol="XAUUSD",
                 near_default=2.0, stale_after=60.0, max_alerts=20, now=time.time,
                 edit=None, answer=None, tz_offset_hours=7.0, flow_ttl=600.0):
        self.db = db
        self.send = send
        self.edit = edit  # คืน False ถ้าข้อความเหมือนเดิม
        self.answer = answer            # answer(callback_query_id, text=None, show_alert=False)
        self.provider = provider
        self.notifier = notifier
        self.owner_ids = set(owner_ids)     # ว่าง = ใครก็ใช้ได้
        self.symbol = symbol
        self.near_default = near_default
        self.stale_after = stale_after
        self.max_alerts = max_alerts
        self.tz_offset_hours = tz_offset_hours
        self._now = now
        self.flows = FlowStore(ttl=flow_ttl, now=now)

    def handle_update(self, update):
        callback = update.get("callback_query")
        if callback:
            self._handle_callback_update(callback)
            return
        message = update.get("message") or {}
        text = message.get("text")
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        if text is None or chat_id is None:
            return
        try:
            reply = self.handle_message(chat_id, text, self._display_name(message))
        except Exception:
            log.exception("จัดการข้อความผิดพลาด")
            reply = Reply(messages.internal_error())
        if reply:
            self._deliver(chat_id, reply)

    @staticmethod
    def _display_name(message):
        chat, sender = message.get("chat") or {}, message.get("from") or {}
        name = chat.get("title") or " ".join(filter(None, [sender.get("first_name"), sender.get("last_name")]))
        if sender.get("username"):
            name = f"{name} @{sender['username']}"
        return name.strip()

    def _deliver(self, chat_id, reply):
        try:
            if reply.markup is not None:
                self.send(chat_id, str(reply), reply_markup=reply.markup)
            else:
                self.send(chat_id, str(reply))
        except TelegramError as e:
            log.warning("ตอบแชท %s ไม่สำเร็จ: %s", chat_id, e)

    def _answer(self, callback_id, text=None, alert=False):
        if self.answer is None or callback_id is None:
            return
        try:
            self.answer(callback_id, text, alert)
        except TelegramError as e:
            log.warning("ตอบ callback ไม่สำเร็จ: %s", e)

    def _handle_callback_update(self, callback):
        callback_id = callback.get("id")
        message = callback.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        if chat_id is None:
            self._answer(callback_id)
            return
        try:
            reply = self.handle_callback(chat_id, callback.get("data") or "")
        except Exception:
            log.exception("จัดการปุ่มผิดพลาด")
            self._answer(callback_id, "เกิดข้อผิดพลาด ลองใหม่อีกครั้ง", True)
            return
        toast = reply.toast
        try:
            if len(reply) == 0:
                pass
            elif reply.edit and message_id is not None and self.edit is not None:
                try:
                    changed = self.edit(chat_id, message_id, str(reply), reply_markup=reply.markup)
                    if changed is False and not toast:
                        toast = "ข้อมูลยังเหมือนเดิม"
                except TelegramError as e:
                    log.warning("แก้ข้อความไม่สำเร็จ (%s) ส่งเป็นข้อความใหม่แทน", e)
                    self._deliver(chat_id, reply)
            else:
                self._deliver(chat_id, reply)
        finally:
            self._answer(callback_id, toast, reply.toast_alert)

    def handle_message(self, chat_id, text, name=""):
        if not self.is_allowed(chat_id):
            log.warning("ข้อความจากแชทที่ยังไม่ได้รับอนุมัติ: chat_id=%s", chat_id)
            return self._request_access(chat_id, text, name)

        parts = text.strip().split()
        if not parts:
            return None
        if not parts[0].startswith("/"):
            flow = self.flows.get(chat_id)
            if flow is not None:
                self.db.register_chat(chat_id)
                return self._flow_text(chat_id, flow, text.strip())
            return Reply(messages.unknown_command(), keyboards.menu_only())

        command = parts[0].lower().split("@")[0]
        args = parts[1:]
        if command == "/cancel":
            return self._cancel_command(chat_id)
        self.flows.clear(chat_id)  # เริ่มคำสั่งใหม่ = ทิ้งขั้นตอนที่ค้าง
        if command in ("/start", "/help", "/menu"):
            self.db.register_chat(chat_id)
            return self._page_help()
        if command == "/users" and self.is_admin(chat_id):
            return self._page_users()
        handlers = {
            "/alert": self._alert, "/alerts": self._alerts, "/delete": self._delete,
            "/price": self._price, "/today": self._today, "/news": self._news,
            "/newssample": self._news_sample, "/newsresult": self._news_result, "/latest": self._latest,
        }
        handler = handlers.get(command)
        if handler is None:
            return Reply(messages.unknown_command(), keyboards.menu_only())
        self.db.register_chat(chat_id)
        return handler(chat_id, args)

    def _alert(self, chat_id, args):
        if not args:
            return self._start_flow(chat_id)
        level = parse_number(args[0])
        if level is None or not (0 < level < MAX_LEVEL):
            return Reply(messages.alert_usage("ราคาที่ระบุไม่ถูกต้อง"), keyboards.alert_usage())

        near = self.near_default
        label_parts = []
        for token in args[1:]:
            low = token.lower()
            if low.startswith("near=") or low.startswith("ใกล้="):
                value = parse_number(token.split("=", 1)[1])
                if value is None or not (0 <= value <= MAX_NEAR):
                    return Reply(messages.alert_usage("ค่า near ต้องเป็นตัวเลข 0-1000 (ดอลลาร์)"),
                                 keyboards.alert_usage())
                near = value
            else:
                label_parts.append(token)
        label = " ".join(label_parts)[:MAX_LABEL]
        try:
            _, text = self._create_alert(chat_id, level, near, label)
        except _Rejected as r:
            return Reply(r.text, keyboards.manage_only())
        return Reply(text, keyboards.after_create())

    def _alerts(self, chat_id, args):
        return self._page_alerts(chat_id)

    def _delete(self, chat_id, args):
        if not args:
            return self._page_del_menu(chat_id)
        if not args[0].isdigit():
            return Reply(messages.delete_usage(), keyboards.manage_only())
        return self._delete_now(chat_id, int(args[0]))

    def _price(self, chat_id, args):
        return self._page_price()

    def _today(self, chat_id, args):
        return self._page_today()

    def _news(self, chat_id, args):
        return self._page_news(0)

    def _news_sample(self, chat_id, args):
        return Reply(self.notifier.sample_text(result=args[:1] == ["result"]))

    def _news_result(self, chat_id, args):
        return Reply(self.notifier.sample_text(result=True))

    def _latest(self, chat_id, args):
        source = getattr(self.notifier, "data_provider", None)
        if source is None:
            return Reply(messages.latest_unavailable(), keyboards.menu_only())
        year = datetime.fromtimestamp(self._now(), timezone.utc).year
        rows = [("CPI สหรัฐ (เทียบปีก่อน)", source.latest("CPI", year), "%"),
                ("NFP การจ้างงานเพิ่มขึ้น", source.latest("NFP", year), "K")]
        return Reply(messages.latest_figures(rows), keyboards.menu_only())

    def _cancel_command(self, chat_id):
        if self.flows.clear(chat_id):
            return Reply(messages.flow_cancelled(), keyboards.after_cancel())
        return Reply(messages.flow_nothing_to_cancel(), keyboards.menu_only())

    def _clock_text(self):
        local = datetime.fromtimestamp(self._now(), timezone(timedelta(hours=self.tz_offset_hours)))
        return local.strftime("%H:%M:%S")

    def _page_help(self):
        return Reply(messages.help_text(self.near_default), keyboards.main_menu())

    def _page_howto(self):
        return Reply(messages.how_to(self.near_default), keyboards.howto())

    def _page_price(self):
        try:
            tick = self.provider.get_tick()
        except ProviderError as e:
            return Reply(messages.price_unavailable(e), keyboards.retry(keyboards.PRICE_R))
        text = messages.price_status(tick, self.provider.seconds_since_new_tick(), self.stale_after,
                                     self._clock_text())
        return Reply(text, keyboards.price())

    def _page_today(self):
        try:
            bars = self.provider.get_daily_bars(10)
        except ProviderError as e:
            return Reply(messages.daily_unavailable(e), keyboards.retry(keyboards.TODAY_R))
        summary = daily.summarize(bars)
        if summary is None:
            return Reply(messages.daily_not_enough(), keyboards.retry(keyboards.TODAY_R))
        return Reply(messages.daily_summary(summary, self.symbol), keyboards.today())

    def _page_news(self, index):
        items = self.notifier.overview_items()
        if not items:
            return Reply(messages.news_overview([]), keyboards.news_empty())
        index = max(0, min(index, len(items) - 1))
        return Reply(messages.news_card(items[index], index + 1, len(items)), keyboards.news(index, len(items)))

    def _page_news_all(self):
        items = self.notifier.overview_items()
        if not items:
            return Reply(messages.news_overview([]), keyboards.news_empty())
        return Reply(messages.news_overview(items), keyboards.news_all())

    def _page_alerts(self, chat_id):
        alerts = self.db.list_active_alerts(chat_id)
        price = None
        if alerts:
            try:
                price = self.provider.get_tick().bid
            except ProviderError:
                pass
        return Reply(messages.alerts_list(alerts, price), keyboards.alerts(bool(alerts)))

    def _page_del_menu(self, chat_id):
        alerts = self.db.list_active_alerts(chat_id)
        if not alerts:
            return Reply(messages.alerts_list([]), keyboards.alerts(False))
        rows = [(a.id, messages.delete_menu_button(a)) for a in alerts]
        return Reply(messages.delete_menu(alerts), keyboards.delete_menu(rows))

    def _own_active_alert(self, chat_id, alert_id):
        """กันดู/ลบของแชทอื่น"""
        alert = self.db.get_alert(alert_id)
        if alert is None or alert.chat_id != chat_id or alert.status != "active":
            return None
        return alert

    def _page_del_ask(self, chat_id, alert_id):
        alert = self._own_active_alert(chat_id, alert_id)
        if alert is None:
            return Reply(messages.delete_not_found(alert_id), keyboards.after_delete())
        return Reply(messages.delete_confirm(alert), keyboards.delete_confirm(alert_id))

    def _delete_now(self, chat_id, alert_id):
        if self.db.delete_alert(chat_id, alert_id):
            return Reply(messages.deleted(alert_id), keyboards.after_delete())
        return Reply(messages.delete_not_found(alert_id), keyboards.after_delete())

    def _create_alert(self, chat_id, level, near, label):
        """คืน (alert_id, ข้อความ)"""
        if self.db.count_active_alerts(chat_id) >= self.max_alerts:
            raise _Rejected(messages.too_many_alerts(self.max_alerts))
        try:
            price = self.provider.get_tick().bid
        except ProviderError as e:
            raise _Rejected(messages.cannot_read_price(e)) from None
        if abs(level - price) < 0.005:
            raise _Rejected(messages.level_equals_price(price))

        side = "up" if level > price else "down"
        inside = near > 0 and abs(level - price) <= near  # อยู่ในระยะตั้งแต่ตอนตั้ง ไม่ต้องเตือน near
        alert_id = self.db.add_alert(chat_id, level, side, near, label, price,
                                     now=self._now(), near_sent=inside)
        warning = ""
        idle = self.provider.seconds_since_new_tick()
        if idle is not None and idle > self.stale_after:
            warning = messages.stale_warning(idle)
        return alert_id, messages.alert_set(alert_id, level, side, near, inside, label, price, warning)

    def _peek_price(self):
        try:
            return self.provider.get_tick().bid
        except ProviderError:
            return None

    def _start_flow(self, chat_id):
        if self.db.count_active_alerts(chat_id) >= self.max_alerts:
            return Reply(messages.too_many_alerts(self.max_alerts), keyboards.manage_only())
        flow = self.flows.start(chat_id)
        return Reply(messages.flow_ask_price(self._peek_price()), keyboards.flow_cancel(flow.fid))

    def _r_review(self, flow, edit):
        flow.step, flow.from_review = STEP_REVIEW, False
        return Reply(messages.flow_review(flow.price, flow.label, flow.near), keyboards.flow_review(flow.fid),
                     edit=edit)

    def _r_name(self, flow, edit):
        flow.step = STEP_NAME_CHOICE
        return Reply(messages.flow_ask_name(flow.price), keyboards.flow_name(flow.fid, editing=flow.from_review),
                     edit=edit)

    def _r_near(self, flow, edit):
        flow.step = STEP_NEAR_CHOICE
        return Reply(messages.flow_ask_near(), keyboards.flow_near(flow.fid, self.near_default), edit=edit)

    def _r_price_prompt(self, flow, edit):
        flow.step = STEP_PRICE
        return Reply(messages.flow_ask_price(self._peek_price()), keyboards.flow_cancel(flow.fid), edit=edit)

    def _current_prompt(self, flow):
        if flow.step == STEP_NAME_CHOICE:
            return Reply(messages.flow_ask_name(flow.price), keyboards.flow_name(flow.fid, flow.from_review))
        if flow.step == STEP_NEAR_CHOICE:
            return Reply(messages.flow_ask_near(), keyboards.flow_near(flow.fid, self.near_default))
        if flow.step == STEP_EDIT:
            return Reply(messages.flow_edit_menu(flow.price, flow.label, flow.near), keyboards.flow_edit(flow.fid))
        return Reply(messages.flow_review(flow.price, flow.label, flow.near), keyboards.flow_review(flow.fid))

    def _flow_text(self, chat_id, flow, text):
        if flow.step not in TEXT_STEPS:
            prompt = self._current_prompt(flow)
            return Reply(messages.flow_hint(str(prompt)), prompt.markup)

        if flow.step == STEP_PRICE:
            value = parse_number(text)
            if value is None or not (0 < value < MAX_LEVEL):
                return Reply(messages.flow_bad_price(), keyboards.flow_cancel(flow.fid))
            flow.price = value
            return self._r_review(flow, False) if flow.from_review else self._r_name(flow, False)

        if flow.step == STEP_NAME_TEXT:
            label = " ".join(text.split())
            if not label:
                return Reply(messages.flow_bad_name("ชื่อว่างเปล่า"), keyboards.flow_cancel(flow.fid))
            if len(label) > MAX_LABEL:
                return Reply(messages.flow_bad_name(f"ชื่อยาวเกิน {MAX_LABEL} ตัวอักษร (ตอนนี้ {len(label)})"),
                             keyboards.flow_cancel(flow.fid))
            flow.label = label
            return self._r_review(flow, False) if flow.from_review else self._r_near(flow, False)

        # STEP_NEAR_TEXT
        value = parse_number(text)
        if value is None or not (0 <= value <= MAX_NEAR):
            return Reply(messages.flow_bad_near(), keyboards.flow_cancel(flow.fid))
        flow.near = value
        return self._r_review(flow, False)

    def _cb_flow(self, chat_id, args):
        if len(args) < 2:
            return self._expired_flow()
        action, fid = args[0], args[1]
        if action == "ok":
            done = self.flows.done_alert(chat_id, fid)
            if done is not None:
                return Reply("", toast=f"บันทึกแจ้งเตือน #{done} ไปแล้ว")
        flow = self.flows.get(chat_id)
        if flow is None or flow.fid != fid:
            return self._expired_flow()

        if action == "cancel":
            self.flows.clear(chat_id)
            return Reply(messages.flow_cancelled(), keyboards.after_cancel(), edit=True)

        wrong_step = Reply("", toast="ขั้นตอนนี้ผ่านไปแล้ว")
        if action == "name":
            if flow.step != STEP_NAME_CHOICE:
                return wrong_step
            flow.step = STEP_NAME_TEXT
            return Reply(messages.flow_ask_name_text(), keyboards.flow_cancel(fid), edit=True)
        if action == "skipname":
            if flow.step != STEP_NAME_CHOICE:
                return wrong_step
            flow.label = ""
            return self._r_review(flow, True) if flow.from_review else self._r_near(flow, True)
        if action == "near":
            if flow.step != STEP_NEAR_CHOICE:
                return wrong_step
            value = parse_number(args[2]) if len(args) > 2 else None
            if value is None or not (0 <= value <= MAX_NEAR):
                return Reply("", toast="ค่า NEAR ไม่ถูกต้อง", toast_alert=True)
            flow.near = value
            return self._r_review(flow, True)
        if action == "nearcustom":
            if flow.step != STEP_NEAR_CHOICE:
                return wrong_step
            flow.step = STEP_NEAR_TEXT
            return Reply(messages.flow_ask_near_text(), keyboards.flow_cancel(fid), edit=True)
        if action == "edit":
            if flow.step != STEP_REVIEW:
                return wrong_step
            flow.step = STEP_EDIT
            return Reply(messages.flow_edit_menu(flow.price, flow.label, flow.near), keyboards.flow_edit(fid),
                         edit=True)
        if action in ("editprice", "editname", "editnear", "back"):
            if flow.step != STEP_EDIT:
                return wrong_step
            if action == "back":
                return self._r_review(flow, True)
            flow.from_review = True
            if action == "editprice":
                return self._r_price_prompt(flow, True)
            if action == "editname":
                return self._r_name(flow, True)
            return self._r_near(flow, True)
        if action == "ok":
            return self._confirm(chat_id, flow)
        return self._expired_flow()

    def _confirm(self, chat_id, flow):
        if flow.step != STEP_REVIEW:
            return Reply("", toast="ขั้นตอนนี้ผ่านไปแล้ว")
        taken = self.flows.take(chat_id, flow.fid)  # กันกดซ้ำ
        if taken is None:
            return Reply("", toast="ขั้นตอนนี้ผ่านไปแล้ว")
        price, near, label = taken.price, taken.near, taken.label
        if price is None or near is None or not (0 < price < MAX_LEVEL) or not (0 <= near <= MAX_NEAR):
            self.flows.restore(chat_id, taken)
            return Reply("", toast="ข้อมูลไม่ครบหรือไม่ถูกต้อง กรุณากด ✏️ แก้ไขข้อมูล", toast_alert=True)
        try:
            alert_id, text = self._create_alert(chat_id, price, near, label)
        except _Rejected as r:
            self.flows.restore(chat_id, taken)
            return Reply(messages.flow_confirm_failed(r.text, price, label, near), keyboards.flow_review(taken.fid),
                         edit=True)
        except Exception:
            log.exception("บันทึกแจ้งเตือนไม่สำเร็จ")
            self.flows.restore(chat_id, taken)
            return Reply(messages.flow_confirm_failed(messages.flow_save_failed(), price, label, near),
                         keyboards.flow_review(taken.fid), edit=True)
        self.flows.mark_done(chat_id, taken.fid, alert_id)
        return Reply(text, keyboards.after_create(), edit=True)

    def _expired_flow(self):
        return Reply(messages.flow_expired(), keyboards.expired(), edit=True, toast="ปุ่มนี้หมดอายุแล้ว")

    def handle_callback(self, chat_id, data):
        if not self.is_allowed(chat_id):
            log.warning("ปุ่มจากแชทที่ยังไม่ได้รับอนุมัติ: chat_id=%s", chat_id)
            return Reply("", toast=messages.not_owner(), toast_alert=True)
        parts = (data or "").split(":")
        if len(parts) < 2 or parts[0] != "g":
            return Reply("", toast="ปุ่มนี้ไม่รองรับแล้ว", toast_alert=True)
        self.db.register_chat(chat_id)
        page, args = parts[1], parts[2:]
        refresh = args == ["r"]

        def shown(reply, edit=False):
            reply.edit = edit
            return reply

        if page == "menu":
            return shown(self._page_help(), refresh)
        if page == "howto":
            return shown(self._page_howto())
        if page == "price":
            return shown(self._page_price(), refresh)
        if page == "today":
            return shown(self._page_today(), refresh)
        if page == "news":
            if not args:
                return shown(self._page_news(0))
            if len(args) == 2 and args[0] == "r" and args[1].isdigit():
                return shown(self._page_news(int(args[1])), True)
        elif page == "newsall":
            return shown(self._page_news_all(), refresh)
        elif page == "alerts":
            return shown(self._page_alerts(chat_id), refresh)
        elif page == "alert" and args == ["new"]:
            self.flows.clear(chat_id)
            return shown(self._start_flow(chat_id))
        elif page == "del":
            if args == ["menu"]:
                return shown(self._page_del_menu(chat_id), True)
            if len(args) == 2 and args[1].isdigit():
                if args[0] == "ask":
                    return shown(self._page_del_ask(chat_id, int(args[1])), True)
                if args[0] == "yes":
                    return shown(self._delete_now(chat_id, int(args[1])), True)
        elif page == "adm":
            return self._cb_admin(chat_id, args)
        elif page == "af":
            return self._cb_flow(chat_id, args)
        return Reply("", toast="ปุ่มนี้ไม่รองรับแล้ว", toast_alert=True)
