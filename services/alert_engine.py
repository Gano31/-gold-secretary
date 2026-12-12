# เฝ้าราคาและยิงแจ้งเตือน
# side เก็บตอนตั้ง (up/down) จึงจับราคาที่กระโดดข้ามระดับได้โดยไม่ต้องจำราคาก่อนหน้า
# mark_fired หลังส่งสำเร็จเท่านั้น ยอมส่งซ้ำดีกว่าแจ้งเตือนหาย
import logging
import threading
import time

from bot import keyboards, messages
from data.provider import ProviderError

log = logging.getLogger(__name__)

OK, DOWN, STALE = "ok", "down", "stale"
NOTIFY_RETRY_SECONDS = 5.0  # กันยิงรัวตอนเน็ตล่ม


class AlertEngine:
    def __init__(self, db, provider, notify, *, stale_after=60.0, poll_seconds=1.0,
                 reconnect_seconds=10.0, heartbeat_seconds=3600.0,
                 now=time.time, mono=time.monotonic):
        self.db = db
        self.provider = provider
        self.notify = notify
        self.stale_after = stale_after
        self.poll_seconds = poll_seconds
        self.reconnect_seconds = reconnect_seconds
        self.heartbeat_seconds = heartbeat_seconds
        self._now = now
        self._mono = mono

        self.state = OK
        self._outage_chats = []  # แชทที่ต้องแจ้งตอนกลับมา
        self._last_reconnect_try = None
        self._retry_after = {}
        self._polls_since_beat = 0
        self._last_beat = mono()
        self._stop = threading.Event()

    def check_once(self):
        self._polls_since_beat += 1
        tick = self._read_price()
        if tick is not None:
            self.evaluate(tick.bid, seen_at=self._mono())
        self._heartbeat()

    def _read_price(self):
        if self.state == DOWN and not self._try_reconnect():
            return None
        try:
            tick = self.provider.get_tick()
        except ProviderError as e:
            self._go_down(str(e))
            return None
        idle = self.provider.seconds_since_new_tick()
        if idle is not None and idle > self.stale_after:
            self._go_stale(idle)
            return None
        self._go_ok()
        return tick

    def evaluate(self, price, seen_at=None):
        for alert in self.db.active_alerts():
            hit = price >= alert.level if alert.side == "up" else price <= alert.level
            if hit:
                if self._send(alert.chat_id, messages.alert_hit(alert, price), (alert.id, "hit"),
                              markup=keyboards.triggered()):
                    self.db.mark_fired(alert.id, price, self._now())
                    self.db.add_metric("alert_fired", 1, self._now())
                    if seen_at is not None:
                        self.db.add_metric("alert_latency_ms", (self._mono() - seen_at) * 1000.0, self._now())
                    log.info("ยิงแจ้งเตือน #%s ระดับ %s ราคา %s", alert.id, alert.level, price)
                continue
            if alert.near_dollars > 0 and not alert.near_sent and abs(price - alert.level) <= alert.near_dollars:
                if self._send(alert.chat_id, messages.alert_near(alert, price), (alert.id, "near"),
                              markup=keyboards.near_notice()):
                    self.db.mark_near_sent(alert.id)

    def _send(self, chat_id, text, key=None, markup=None):
        if key is not None:
            wait_until = self._retry_after.get(key)
            if wait_until is not None and self._mono() < wait_until:
                return False
        try:
            if markup is None:
                self.notify(chat_id, text)
            else:
                self.notify(chat_id, text, reply_markup=markup)     # ปุ่มใต้ข้อความ (ตั้งใหม่/ดูรายการ)
        except Exception as e:
            log.warning("ส่งข้อความหาแชท %s ไม่สำเร็จ: %s", chat_id, e)
            self.db.add_metric("notify_failed", 1, self._now())
            if key is not None:
                self._retry_after[key] = self._mono() + NOTIFY_RETRY_SECONDS
            return False
        if key is not None:
            self._retry_after.pop(key, None)
        return True

    def _announce(self, text):
        chats = self.db.chat_ids_with_active_alerts()
        self._outage_chats = chats
        for chat_id in chats:
            self._send(chat_id, text, markup=keyboards.feed_issue())

    def _go_down(self, reason):
        if self.state == OK:
            log.error("MT5 หลุด: %s", reason)
            self.db.add_metric("mt5_outage", 1, self._now())
            self._announce(messages.feed_down(reason))
        self.state = DOWN
        # รอบหน้าลองต่อใหม่ทันที
        self._last_reconnect_try = None

    def _go_stale(self, idle):
        if self.state == OK:
            log.warning("ราคานิ่ง %.0f วินาที", idle)
            self.db.add_metric("price_stale", 1, self._now())
            self._announce(messages.feed_stale(idle))
        self.state = STALE

    def _go_ok(self):
        if self.state != OK:
            log.info("ราคากลับมาปกติ (จากสถานะ %s)", self.state)
            for chat_id in self._outage_chats:
                self._send(chat_id, messages.feed_recovered(), markup=keyboards.feed_recovered())
            self._outage_chats = []
            self.state = OK

    def _try_reconnect(self):
        now = self._mono()
        if self._last_reconnect_try is not None and now - self._last_reconnect_try < self.reconnect_seconds:
            return False
        self._last_reconnect_try = now
        try:
            self.provider.shutdown()
        except Exception:
            pass
        try:
            self.provider.connect()
        except ProviderError as e:
            log.warning("ต่อ MT5 ใหม่ไม่สำเร็จ: %s", e)
            return False
        log.info("ต่อ MT5 ใหม่สำเร็จ")
        return True

    def _heartbeat(self):
        if self._mono() - self._last_beat >= self.heartbeat_seconds:
            log.info("engine ยังทำงานอยู่ · สถานะ=%s · เช็กราคา %d รอบ", self.state, self._polls_since_beat)
            self.db.add_metric("polls", self._polls_since_beat, self._now())
            self._polls_since_beat = 0
            self._last_beat = self._mono()

    def run_forever(self):
        log.info("Alert Engine เริ่มทำงาน (เช็กทุก %.1f วินาที)", self.poll_seconds)
        while not self._stop.is_set():
            try:
                self.check_once()
            except Exception:
                log.exception("Alert Engine ผิดพลาด (ทำงานต่อ)")
            self._stop.wait(self.poll_seconds)

    def stop(self):
        self._stop.set()
