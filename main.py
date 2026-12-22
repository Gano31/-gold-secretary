import logging
import sys
import threading
import time
from datetime import datetime, timezone

import config
from bot.handlers import SecretaryBot
from bot.telegram_api import TelegramAPI, TelegramError
from data.mt5 import MT5Provider
from data.provider import ProviderError
from services import mt5_calendar
from services.alert_engine import AlertEngine
from services.news_calendar import NewsNotifier, load_events
from services.news_data import BlsProvider
from storage.db import Database

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logging.getLogger("urllib3").setLevel(logging.WARNING)
log = logging.getLogger("main")


_last_counts = None


def load_news_events():
    """ไฟล์ที่กรอกเอง + ไฟล์จาก MT5 ถ้าอันไหนพังก็ใช้อีกอันได้"""
    global _last_counts
    manual, auto = [], []
    try:
        manual = load_events(config.NEWS_FILE)
    except FileNotFoundError:
        pass
    except ValueError as e:
        log.error("ไฟล์ปฏิทินข่าวผิดรูปแบบ: %s (ข้ามไฟล์นี้จนกว่าจะแก้)", e)
    try:
        auto = mt5_calendar.load_export(config.MT5_CALENDAR_FILE, datetime.now(timezone.utc))
    except FileNotFoundError:
        pass
    except (ValueError, KeyError) as e:
        log.error("ไฟล์ปฏิทินจาก MT5 ผิดรูปแบบ: %s", e)
    events = mt5_calendar.merge(manual, auto)
    counts = (len(manual), len(auto), len(events))
    if counts != _last_counts:  # โหลดซ้ำทุก 5 นาที log เฉพาะตอนเปลี่ยน
        log.info("ปฏิทินข่าว %d รายการ (กรอกเอง %d, จาก MT5 %d)", counts[2], counts[0], counts[1])
        if not auto:
            log.info("ยังไม่มีปฏิทินจาก MT5 (%s) ติดตั้ง EA ตาม README เพื่อดึงข่าวอัตโนมัติ",
                     config.MT5_CALENDAR_FILE)
        _last_counts = counts
    return events


def skip_pending_updates(api):
    """ไม่รันคำสั่งที่ค้างตอนบอทปิด"""
    try:
        pending = api.get_updates(offset=-1, timeout=0)
    except TelegramError as e:
        log.warning("เช็กข้อความค้างไม่สำเร็จ: %s", e)
        return None
    return pending[-1]["update_id"] + 1 if pending else None


def main():
    try:
        api = TelegramAPI(config.TELEGRAM_TOKEN)
        db = Database(config.DB_PATH)
        provider = MT5Provider(config.MT5_SYMBOL, path=config.MT5_PATH, login=config.MT5_LOGIN,
                               password=config.MT5_PASSWORD, server=config.MT5_SERVER)
    except (TelegramError, ProviderError) as e:
        log.error("เริ่มระบบไม่ได้: %s", e)
        sys.exit(1)
    try:
        provider.connect()
        log.info("เชื่อม MT5 สำเร็จ: %s", provider.terminal_info())
    except ProviderError as e:
        # บอทยังรับคำสั่งได้ alert engine จะต่อ MT5 ใหม่ให้เอง
        log.warning("%s (เปิดบอทต่อ จะลองเชื่อมใหม่เป็นระยะ)", e)

    def send_html(chat_id, text, reply_markup=None):
        api.send(chat_id, text, reply_markup=reply_markup, parse_mode="HTML")

    def edit_html(chat_id, message_id, text, reply_markup=None):
        return api.edit_message_text(chat_id, message_id, text, reply_markup=reply_markup, parse_mode="HTML")

    for owner_id in config.TELEGRAM_OWNER_IDS:
        db.register_chat(owner_id)
    if config.TELEGRAM_OWNER_IDS:
        db.keep_chats(config.TELEGRAM_OWNER_IDS)

    engine = AlertEngine(db, provider, send_html, stale_after=config.STALE_AFTER_SECONDS,
                         poll_seconds=config.POLL_SECONDS, reconnect_seconds=config.RECONNECT_SECONDS,
                         heartbeat_seconds=config.HEARTBEAT_SECONDS)
    notifier = NewsNotifier(db, load_news_events(), send_html,
                            extra_chat_ids=config.TELEGRAM_OWNER_IDS, offset_hours=config.TZ_OFFSET_HOURS,
                            loader=load_news_events,
                            data_provider=BlsProvider(api_key=config.BLS_API_KEY,
                                                      # เว้นระยะไม่ให้เกินโควตา BLS ต่อวัน
                                                      retry_seconds=60 if config.BLS_API_KEY else 900))
    bot = SecretaryBot(db, send_html, provider, notifier, owner_ids=config.TELEGRAM_OWNER_IDS,
                       edit=edit_html, answer=api.answer_callback_query,
                       tz_offset_hours=config.TZ_OFFSET_HOURS,
                       symbol=config.MT5_SYMBOL, near_default=config.NEAR_DEFAULT_DOLLARS,
                       stale_after=config.STALE_AFTER_SECONDS, max_alerts=config.MAX_ALERTS_PER_CHAT)

    threading.Thread(target=engine.run_forever, daemon=True, name="alert-engine").start()
    threading.Thread(target=notifier.run_forever, args=(config.NEWS_CHECK_SECONDS,),
                     daemon=True, name="news-notifier").start()

    commands = [
        ("alert", "ตั้งแจ้งเตือนราคา"), ("alerts", "ดูแจ้งเตือนที่ตั้งไว้"), ("delete", "ลบแจ้งเตือน"),
        ("price", "ดูราคาปัจจุบัน"), ("today", "ข้อมูลรายวัน/เทรนด์"), ("news", "ข่าวที่จะมาถึง"),
        ("latest", "ตัวเลข CPI/NFP ล่าสุด"), ("cancel", "ยกเลิกการตั้งแจ้งเตือนที่ค้างอยู่"), ("help", "เมนูหลัก/วิธีใช้")]
    admin_commands = commands + [("users", "จัดการผู้ใช้")]
    try:
        api.set_commands(commands)
        for owner_id in config.TELEGRAM_OWNER_IDS:
            api.set_commands(admin_commands, chat_id=owner_id)
    except TelegramError as e:
        log.warning("ตั้งเมนูคำสั่งไม่สำเร็จ (ไม่กระทบการทำงาน): %s", e)

    offset = skip_pending_updates(api)
    log.info("ระบบพร้อมทำงาน — เปิด Telegram แล้วพิมพ์ /start ที่บอท (กด Ctrl+C เพื่อหยุด)")
    try:
        while True:
            try:
                updates = api.get_updates(offset, timeout=30)
            except TelegramError as e:
                log.warning("รับข้อความไม่สำเร็จ: %s (ลองใหม่ใน 5 วินาที)", e)
                time.sleep(5)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                bot.handle_update(update)
    except KeyboardInterrupt:
        log.info("กำลังหยุดระบบ...")
    finally:
        engine.stop()
        notifier.stop()
        provider.shutdown()
        db.close()


if __name__ == "__main__":
    main()
