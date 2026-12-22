# ปฏิทินข่าว: แจ้งก่อนประกาศ 1 วัน, 15 นาที และสรุปผลเมื่อตัวเลขออก
import json
import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from bot import messages
from services import news_templates

log = logging.getLogger(__name__)

DAY_BEFORE = "day_before"
SOON = "soon"
RESULT = "result"

RECENT_HOURS = 24  # ประกาศแล้วยังโชว์ใน /news
RESULT_HOURS = 6  # รอตัวเลขจริงเพื่อส่งสรุปผลนานสุดเท่านี้
ACTUAL_SOURCE_TYPES = ("CPI", "NFP")  # ข่าวที่ดึงค่าจริงได้

_WEEKDAYS_TH = ["จ.", "อ.", "พ.", "พฤ.", "ศ.", "ส.", "อา."]
_MONTHS_TH = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


@dataclass(frozen=True)
class Event:
    id: str
    type: str
    title: str
    time_utc: datetime
    impact: str = "high"
    # forecast/previous กรอกเอง, ref_* คือเดือนของตัวเลข
    ref_year: Optional[int] = None
    ref_month: Optional[int] = None
    forecast: Optional[float] = None
    previous: Optional[float] = None
    unit: str = "%"
    actual: Optional[float] = None  # กรอกเองได้ ใช้แทนค่าจาก BLS


@dataclass(frozen=True)
class NewsLine:
    title: str
    when: str
    impact: str
    forecast: Optional[float]
    previous: Optional[float]
    actual: Optional[float]
    actual_supported: bool
    seconds_until: float  # ติดลบ = ประกาศแล้ว
    unit: str = "%"
    effect: Optional[dict] = None


def _opt_number(raw, key, no):
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"ข่าวลำดับที่ {no} ฟิลด์ {key} ต้องเป็นตัวเลข (หรือ null)")
    return float(value)


def _opt_ref(raw, no):
    year, month = raw.get("ref_year"), raw.get("ref_month")
    if year is None and month is None:
        return None, None
    ok = (isinstance(year, int) and not isinstance(year, bool) and isinstance(month, int)
          and not isinstance(month, bool) and 2000 <= year <= 2100 and 1 <= month <= 12)
    if not ok:
        raise ValueError(f"ข่าวลำดับที่ {no} ต้องใส่ ref_year (เช่น 2026) และ ref_month (1-12) คู่กัน")
    return year, month


def parse_utc(text):
    """บังคับให้มี timezone"""
    value = text.strip()
    if value.endswith("Z") or value.endswith("z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError(f"เวลา '{text}' ไม่ระบุ timezone (ต้องลงท้าย Z หรือ +00:00)")
    return dt.astimezone(timezone.utc)


def load_events(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    raw_events = data.get("events") if isinstance(data, dict) else None
    if not isinstance(raw_events, list):
        raise ValueError("ไฟล์ปฏิทินต้องเป็น {\"events\": [ ... ]}")
    events, seen = [], set()
    for i, raw in enumerate(raw_events):
        try:
            ref_year, ref_month = _opt_ref(raw, i + 1)
            event = Event(id=str(raw["id"]), type=str(raw["type"]).upper(), title=str(raw["title"]),
                          time_utc=parse_utc(str(raw["time_utc"])), impact=str(raw.get("impact", "high")),
                          ref_year=ref_year, ref_month=ref_month,
                          forecast=_opt_number(raw, "forecast", i + 1),
                          previous=_opt_number(raw, "previous", i + 1),
                          unit=str(raw.get("unit", "K" if str(raw["type"]).upper() == "NFP" else "%")),
                          actual=_opt_number(raw, "actual", i + 1))
        except KeyError as e:
            raise ValueError(f"ข่าวลำดับที่ {i + 1} ขาดฟิลด์ {e}") from None
        if event.id in seen:
            raise ValueError(f"id ซ้ำในไฟล์ปฏิทิน: {event.id}")
        seen.add(event.id)
        events.append(event)
    return sorted(events, key=lambda e: e.time_utc)


def format_thai_datetime(dt_utc, offset_hours=7):
    local = dt_utc.astimezone(timezone(timedelta(hours=offset_hours)))
    return (f"{_WEEKDAYS_TH[local.weekday()]} {local.day} {_MONTHS_TH[local.month - 1]} {local.year + 543}"
            f" · {local:%H:%M} น.")


class NewsNotifier:
    """หลังพ้นช่วงแจ้งแล้วจะไม่ส่งย้อนหลัง"""

    def __init__(self, db, events, notify, extra_chat_ids=(), offset_hours=7,
                 clock=lambda: datetime.now(timezone.utc), data_provider=None,
                 loader=None, reload_seconds=300):
        self.db = db
        self.data_provider = data_provider
        self.events = list(events)
        self.loader = loader  # โหลดปฏิทินใหม่เป็นระยะ (ไฟล์จาก MT5 อัปเดตตลอด)
        self.reload_seconds = reload_seconds
        self._loaded_at = clock()
        self.notify = notify
        self.extra_chat_ids = [c for c in extra_chat_ids if c is not None]
        self.offset_hours = offset_hours
        self._clock = clock
        self._stop = threading.Event()

    def due(self, now):
        result = []
        for ev in self.events:
            until = ev.time_utc - now
            if timedelta(minutes=15) < until <= timedelta(hours=24):
                result.append((ev, DAY_BEFORE))
            elif timedelta(0) < until <= timedelta(minutes=15):
                result.append((ev, SOON))
        return result

    def upcoming(self, now=None, days=14):
        now = now or self._clock()
        limit = now + timedelta(days=days)
        return [e for e in self.events if now < e.time_utc <= limit]

    def recent(self, now=None, hours=RECENT_HOURS):
        now = now or self._clock()
        return [e for e in self.events if now - timedelta(hours=hours) <= e.time_utc <= now]

    def recipients(self):
        return sorted(set(self.db.chat_ids()) | set(self.extra_chat_ids))

    def _can_fetch_actual(self, event):
        return (self.data_provider is not None and event.type in ACTUAL_SOURCE_TYPES
                and event.ref_year is not None and event.ref_month is not None)

    def figures(self, event, now=None):
        """previous ในไฟล์ปฏิทินมาก่อนค่าจาก BLS"""
        now = now or self._clock()
        previous, actual = event.previous, None
        released = now >= event.time_utc
        if released and event.actual is not None:
            actual = event.actual
        if released and self._can_fetch_actual(event) and (actual is None or previous is None):
            try:
                kind = () if event.type == "CPI" else (event.type,)
                snap = self.data_provider.get(event.ref_year, event.ref_month, *kind)
            except Exception:
                log.exception("ดึงตัวเลขจริงของ %s ผิดพลาด (ข้าม)", event.id)
                snap = {}
            if actual is None:
                actual = snap.get("actual")
            if previous is None:
                previous = snap.get("previous")
        return event.forecast, previous, actual

    def _line(self, event, now):
        forecast, previous, actual = self.figures(event, now)
        return NewsLine(title=event.title, when=format_thai_datetime(event.time_utc, self.offset_hours),
                        impact=event.impact, forecast=forecast, previous=previous, actual=actual,
                        actual_supported=self._can_fetch_actual(event),
                        seconds_until=(event.time_utc - now).total_seconds(), unit=event.unit,
                        effect=news_templates.result_effect(event.type, actual, forecast, previous))

    def overview_items(self, now=None, days=14):
        now = now or self._clock()
        return [self._line(e, now) for e in self.recent(now) + self.upcoming(now, days)]

    def build_text(self, event, kind):
        tpl = news_templates.template_for(event.type)
        when = format_thai_datetime(event.time_utc, self.offset_hours)
        builder = messages.news_day_before if kind == DAY_BEFORE else messages.news_soon
        figures = self._line(event, self._clock())
        return builder(event.title, when, tpl, news_templates.DISCLAIMER, figures=figures, code=event.type)

    def upcoming_items(self, now=None, days=14):
        return [(e.title, format_thai_datetime(e.time_utc, self.offset_hours)) for e in self.upcoming(now, days)]

    def _maybe_reload(self, now):
        if self.loader is None or (now - self._loaded_at).total_seconds() < self.reload_seconds:
            return
        self._loaded_at = now
        try:
            self.events = list(self.loader())
        except Exception:
            log.exception("โหลดปฏิทินข่าวใหม่ไม่สำเร็จ (ใช้ชุดเดิม)")

    def tick(self, now=None):
        now = now or self._clock()
        self._maybe_reload(now)
        chats = self.recipients()
        sent = 0
        released = [(e, RESULT) for e in self.recent(now, RESULT_HOURS)]
        for event, kind in self.due(now) + released:
            text = None
            for chat_id in chats:
                if self.db.news_was_sent(event.id, kind, chat_id):
                    continue
                if text is None:
                    if kind == RESULT:
                        line = self._line(event, now)
                        if line.actual is None:
                            break  # ตัวเลขยังไม่ออก รอบหน้าเช็กใหม่
                        text = messages.news_result(line, news_templates.DISCLAIMER)
                    else:
                        text = self.build_text(event, kind)
                try:
                    self.notify(chat_id, text)
                except Exception as e:  # ไม่ mark รอบหน้าลองใหม่
                    log.warning("ส่งข่าว %s (%s) ให้แชท %s ไม่สำเร็จ: %s", event.id, kind, chat_id, e)
                    self.db.add_metric("notify_failed", 1, note=f"news:{event.id}")
                    continue
                self.db.mark_news_sent(event.id, kind, chat_id)
                sent += 1
        return sent

    def run_forever(self, check_seconds=30):
        log.info("News notifier เริ่มทำงาน (%d ข่าวในปฏิทิน)", len(self.events))
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("News notifier ผิดพลาด (ทำงานต่อ)")
            self._stop.wait(check_seconds)

    def stop(self):
        self._stop.set()
