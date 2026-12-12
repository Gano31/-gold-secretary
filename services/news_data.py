# CPI จาก BLS คำนวณ YoY จาก CPI-U (ไม่ปรับฤดูกาล)
# สมัคร key: https://data.bls.gov/registrationEngine/
import logging
import threading
import time

import requests

log = logging.getLogger(__name__)

BLS_V1 = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
BLS_V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
CPI_SERIES = "CUUR0000SA0"


class NewsDataError(Exception):
    pass


def parse_cpi_index(body):
    """คืน {(ปี, เดือน): ดัชนี}"""
    if not isinstance(body, dict) or body.get("status") != "REQUEST_SUCCEEDED":
        message = body.get("message") if isinstance(body, dict) else body
        raise NewsDataError(f"BLS ตอบผิดปกติ: {message}")
    index = {}
    try:
        for row in body["Results"]["series"][0]["data"]:
            period = row["period"]
            if not period.startswith("M") or period == "M13":  # M13 = ค่าเฉลี่ยทั้งปี
                continue
            if row["value"] in ("", "-"):  # บางเดือนไม่มีค่า
                continue
            index[(int(row["year"]), int(period[1:]))] = float(row["value"])
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise NewsDataError(f"รูปแบบข้อมูลจาก BLS เปลี่ยนไป: {e!r}") from None
    return index


def fetch_cpi_index(year, api_key=None, timeout=15, http=None):
    payload = {"seriesid": [CPI_SERIES], "startyear": str(year - 2), "endyear": str(year)}
    url = BLS_V1
    if api_key:
        payload["registrationkey"] = api_key
        url = BLS_V2
    try:
        resp = (http or requests).post(url, json=payload, timeout=timeout)
        resp.raise_for_status()
        body = resp.json()
    except (requests.RequestException, ValueError) as e:
        raise NewsDataError(f"ติดต่อ BLS ไม่ได้ ({type(e).__name__})") from None
    return parse_cpi_index(body)


def cpi_yoy(index, year, month):
    """ปัด 1 ตำแหน่งตามที่ BLS รายงาน"""
    now, base = index.get((year, month)), index.get((year - 1, month))
    if now is None or base is None:
        return None
    return round((now / base - 1) * 100, 1)


def cpi_snapshot(index, year, month):
    prev_year, prev_month = (year, month - 1) if month > 1 else (year - 1, 12)
    return {"actual": cpi_yoy(index, year, month),
            "previous": cpi_yoy(index, prev_year, prev_month)}


class CpiProvider:
    """มีแคช กันเกินโควตา BLS"""

    def __init__(self, api_key=None, retry_seconds=30.0, clock=time.monotonic):
        self._key = api_key
        self._retry = retry_seconds
        self._clock = clock
        self._cache = {}
        self._lock = threading.Lock()

    def get(self, year, month):
        with self._lock:
            now = self._clock()
            hit = self._cache.get((year, month))
            if hit and (hit[0]["actual"] is not None or now - hit[1] < self._retry):
                return hit[0]
            try:
                snap = cpi_snapshot(fetch_cpi_index(year, self._key), year, month)
            except NewsDataError as e:
                log.warning("ดึงค่า CPI จาก BLS ไม่สำเร็จ: %s", e)
                snap = hit[0] if hit else {"actual": None, "previous": None}
            self._cache[(year, month)] = (snap, now)
            return snap
