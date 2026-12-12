# เรียก Telegram Bot API ด้วย requests
import html
import logging
import re

import requests

log = logging.getLogger(__name__)
MAX_TEXT = 4000  # Telegram จำกัด 4096
_TAG = re.compile(r"<[^>]+>")


class TelegramError(Exception):
    pass


def _clip(text, parse_mode=None):
    """HTML ตัดที่ท้ายบรรทัด กันแท็กขาด"""
    if len(text) <= MAX_TEXT:
        return text
    if parse_mode == "HTML":
        cut = text.rfind("\n", 0, MAX_TEXT)
        if cut > 0:
            return text[:cut]
    return text[:MAX_TEXT]


def _plain(text):
    """ใช้ตอน Telegram parse HTML ไม่ได้"""
    return html.unescape(_TAG.sub("", text))


def _is_parse_error(error):
    return "can't parse entities" in str(error).lower()


def _is_not_modified(error):
    return "message is not modified" in str(error).lower()


class TelegramAPI:
    BASE = "https://api.telegram.org"

    def __init__(self, token, session=None):
        if not token:
            raise TelegramError("ไม่พบ TELEGRAM_TOKEN ในไฟล์ .env")
        self._token = token
        self._http = session or requests.Session()

    def _call(self, method, payload=None, timeout=15):
        url = f"{self.BASE}/bot{self._token}/{method}"
        try:
            resp = self._http.post(url, json=payload or {}, timeout=timeout)
        except requests.RequestException as e:
            # ห้าม log error ดิบ เพราะ URL มี token
            raise TelegramError(f"เชื่อมต่อ Telegram ไม่ได้ ({type(e).__name__})") from None
        try:
            data = resp.json()
        except ValueError:
            raise TelegramError(f"Telegram ตอบกลับผิดรูปแบบ (HTTP {resp.status_code})") from None
        if not data.get("ok"):
            raise TelegramError(f"Telegram ปฏิเสธคำสั่ง {method}: {data.get('description', 'ไม่ทราบสาเหตุ')}")
        return data["result"]

    def send(self, chat_id, text, reply_markup=None, parse_mode=None):
        """ถ้า HTML พังจะส่งใหม่เป็นข้อความธรรมดา"""
        payload = {"chat_id": chat_id, "text": _clip(text, parse_mode)}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            return self._call("sendMessage", payload)
        except TelegramError as e:
            if not (parse_mode and _is_parse_error(e)):
                raise
            log.warning("Telegram อ่าน HTML ไม่ได้ ส่งซ้ำเป็นข้อความล้วน")
            payload.pop("parse_mode")
            payload["text"] = _clip(_plain(text))
            return self._call("sendMessage", payload)

    def edit_message_text(self, chat_id, message_id, text, reply_markup=None, parse_mode=None):
        """คืน False ถ้าข้อความเหมือนเดิม"""
        payload = {"chat_id": chat_id, "message_id": message_id, "text": _clip(text, parse_mode)}
        if parse_mode:
            payload["parse_mode"] = parse_mode
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            self._call("editMessageText", payload)
        except TelegramError as e:
            if _is_not_modified(e):
                return False
            if not (parse_mode and _is_parse_error(e)):
                raise
            log.warning("Telegram อ่าน HTML ไม่ได้ แก้ข้อความซ้ำเป็นข้อความล้วน")
            payload.pop("parse_mode")
            payload["text"] = _clip(_plain(text))
            try:
                self._call("editMessageText", payload)
            except TelegramError as e2:
                if _is_not_modified(e2):
                    return False
                raise
        return True

    def answer_callback_query(self, callback_query_id, text=None, show_alert=False):
        payload = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text[:200]
            if show_alert:
                payload["show_alert"] = True
        self._call("answerCallbackQuery", payload)

    def get_updates(self, offset=None, timeout=30):
        payload = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        return self._call("getUpdates", payload, timeout=timeout + 10)

    def set_commands(self, commands, chat_id=None):
        """ใส่ chat_id = เมนูเฉพาะแชทนั้น"""
        payload = {"commands": [{"command": c, "description": d} for c, d in commands]}
        if chat_id is not None:
            payload["scope"] = {"type": "chat", "chat_id": chat_id}
        self._call("setMyCommands", payload)
