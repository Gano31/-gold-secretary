# อ่านปฏิทินข่าวที่ EA mql5/GTQC_CalendarExport.mq5 เขียนไว้ แล้วรวมกับไฟล์ที่กรอกเอง
import json
import logging
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from services.news_calendar import _MONTHS_TH, Event, parse_utc

log = logging.getLogger(__name__)

# ชื่อข่าวในปฏิทิน MT5 (ตัวเล็ก) -> ประเภทที่บอทรู้จัก
NAMES = {
    "nonfarm payrolls": "NFP",
    "cpi y/y": "CPI",
    "fed interest rate decision": "FOMC",
    "core pce price index y/y": "PCE",
}
# ค่าจาก MT5 แปลงเป็นหน่วยพัน ให้ตรงกับ BLS
_TO_THOUSANDS = {"CALENDAR_MULTIPLIER_NONE": 0.001, "CALENDAR_MULTIPLIER_THOUSANDS": 1,
                 "CALENDAR_MULTIPLIER_MILLIONS": 1000}
SAME_EVENT_WITHIN = timedelta(hours=12)
STALE_AFTER = timedelta(days=1)


def _title(kind, month):
    m = f" เดือน {_MONTHS_TH[month - 1]}" if month else ""
    return {"NFP": f"ตัวเลขการจ้างงานนอกภาคเกษตร (NFP){m}",
            "CPI": f"ดัชนีราคาผู้บริโภค (CPI) สหรัฐ{m}",
            "FOMC": "Fed ประกาศอัตราดอกเบี้ย (FOMC)",
            "PCE": f"ดัชนีราคา PCE พื้นฐาน{m}"}[kind]


def _period(text):
    """'2026.11.01' -> (2026, 11)"""
    try:
        year, month = (int(x) for x in text.split(".")[:2])
        return year, month
    except (AttributeError, ValueError):
        return None, None


def _scale(value, kind, multiplier):
    if value is None:
        return None
    value = float(value)
    if kind == "NFP":
        value *= _TO_THOUSANDS.get(multiplier, 1)
        return round(value)
    return round(value, 2)


def parse_export(data, now=None):
    """คืน (events, ชื่อข่าวที่ไม่รู้จัก)"""
    raw_events = data.get("events") if isinstance(data, dict) else None
    if not isinstance(raw_events, list):
        raise ValueError("ไฟล์ปฏิทินจาก MT5 ต้องเป็น {\"events\": [ ... ]}")
    exported = data.get("exported_at_utc")
    if now and exported and now - parse_utc(exported) > STALE_AFTER:
        log.warning("ปฏิทินจาก MT5 ไม่ได้อัปเดตตั้งแต่ %s (EA ยังรันอยู่ไหม?)", exported)
    events, unknown = [], set()
    for raw in raw_events:
        name = str(raw.get("name", "")).strip()
        kind = NAMES.get(name.lower())
        if kind is None:
            unknown.add(name)
            continue
        year, month = _period(raw.get("period"))
        multiplier = raw.get("multiplier")
        ref = kind in ("CPI", "NFP") and year is not None
        events.append(Event(id=f"mt5-{raw['id']}", type=kind, title=_title(kind, month),
                            time_utc=parse_utc(str(raw["time_utc"])), impact="high",
                            ref_year=year if ref else None, ref_month=month if ref else None,
                            forecast=_scale(raw.get("forecast"), kind, multiplier),
                            previous=_scale(raw.get("previous"), kind, multiplier),
                            unit="K" if kind == "NFP" else "%",
                            actual=_scale(raw.get("actual"), kind, multiplier)))
    return events, sorted(unknown)


def load_export(path, now=None):
    with open(path, encoding="utf-8-sig") as f:
        return parse_export(json.load(f), now)[0]


def _pick(manual, auto):
    return manual if manual is not None else auto


def merge(manual, auto):
    """ข่าวเดียวกัน = ประเภทเดียวกันห่างกันไม่เกิน 12 ชม. ค่าที่กรอกเองมาก่อน เวลาใช้ของ MT5"""
    merged, used = [], set()
    for ev in manual:
        match = next((a for a in auto if a.id not in used and a.type == ev.type
                      and abs(a.time_utc - ev.time_utc) <= SAME_EVENT_WITHIN), None)
        if match is None:
            merged.append(ev)
            continue
        used.add(match.id)
        merged.append(replace(ev, time_utc=match.time_utc,
                              forecast=_pick(ev.forecast, match.forecast),
                              previous=_pick(ev.previous, match.previous),
                              actual=_pick(ev.actual, match.actual),
                              ref_year=_pick(ev.ref_year, match.ref_year),
                              ref_month=_pick(ev.ref_month, match.ref_month)))
    merged += [a for a in auto if a.id not in used]
    return sorted(merged, key=lambda e: e.time_utc)


if __name__ == "__main__":
    # เช็กไฟล์จาก EA: python -m services.mt5_calendar
    import config

    sys.stdout.reconfigure(encoding="utf-8")
    with open(config.MT5_CALENDAR_FILE, encoding="utf-8-sig") as f:
        data = json.load(f)
    found, unknown = parse_export(data, datetime.now(timezone.utc))
    print(f"ไฟล์: {config.MT5_CALENDAR_FILE}\nอัปเดตล่าสุด: {data.get('exported_at_utc')}\n")
    for ev in found:
        print(f"{ev.time_utc:%Y-%m-%d %H:%M}Z  {ev.type:<5} {ev.title}  "
              f"คาด={ev.forecast} ก่อน={ev.previous} จริง={ev.actual}")
    print(f"\nข่าวผลกระทบสูงที่ไม่ได้ใช้: {', '.join(unknown) or '-'}")
