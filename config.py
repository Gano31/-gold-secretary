# ค่าตั้งต้น อ่านจาก .env
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _int_or_none(value):
    value = (value or "").strip()
    return int(value) if value else None


def _float(name, default):
    raw = os.getenv(name, "").strip()
    return float(raw) if raw else float(default)


TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
# แอดมิน (หลายคนคั่นด้วย ,) คนอื่นต้องได้รับอนุมัติก่อน ถ้าเว้นว่างใครก็ใช้ได้
TELEGRAM_OWNER_IDS = [int(x) for x in os.getenv("TELEGRAM_OWNER_ID", "").split(",") if x.strip()]

DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "secretary.db"))

# ต้องตรงกับชื่อใน Market Watch
MT5_SYMBOL = os.getenv("MT5_SYMBOL", "XAUUSD").strip()
MT5_PATH = os.getenv("MT5_PATH", "").strip() or None
# เว้นว่าง = ใช้บัญชีที่ MT5 ล็อกอินอยู่
MT5_LOGIN = _int_or_none(os.getenv("MT5_LOGIN"))
MT5_PASSWORD = os.getenv("MT5_PASSWORD", "").strip() or None
MT5_SERVER = os.getenv("MT5_SERVER", "").strip() or None

POLL_SECONDS = _float("POLL_SECONDS", 1.0)
STALE_AFTER_SECONDS = _float("STALE_AFTER_SECONDS", 60)
RECONNECT_SECONDS = _float("RECONNECT_SECONDS", 10)
HEARTBEAT_SECONDS = _float("HEARTBEAT_SECONDS", 3600)
NEAR_DEFAULT_DOLLARS = _float("NEAR_DEFAULT_DOLLARS", 2.0)  # 0 = ปิด
MAX_ALERTS_PER_CHAT = int(_float("MAX_ALERTS_PER_CHAT", 20))

NEWS_FILE = os.getenv("NEWS_FILE", os.path.join(BASE_DIR, "data", "news_calendar.json"))
# ไฟล์ที่ EA mql5/GTQC_CalendarExport.mq5 เขียน (โฟลเดอร์ Common\Files ของ MT5)
MT5_CALENDAR_FILE = os.getenv("MT5_CALENDAR_FILE", "").strip() or os.path.join(
    os.getenv("APPDATA", ""), "MetaQuotes", "Terminal", "Common", "Files", "gtqc_calendar.json")
NEWS_CHECK_SECONDS = _float("NEWS_CHECK_SECONDS", 30)
TZ_OFFSET_HOURS = _float("TZ_OFFSET_HOURS", 7)  # เวลาไทย
# ไม่มี key ก็ใช้ได้ แต่จำกัด 25 ครั้ง/วัน
BLS_API_KEY = os.getenv("BLS_API_KEY", "").strip() or None
