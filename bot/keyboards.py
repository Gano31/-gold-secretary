# callback_data: g:<หน้า>[:ค่า]  ลงท้าย :r คือแก้ข้อความเดิม (จำกัด 64 ไบต์)
from typing import List

MENU, MENU_R = "g:menu", "g:menu:r"
PRICE, PRICE_R = "g:price", "g:price:r"
TODAY, TODAY_R = "g:today", "g:today:r"
NEWS = "g:news"
NEWS_R = "g:news:r:"  # ต่อด้วยลำดับข่าว
NEWS_ALL, NEWS_ALL_R = "g:newsall", "g:newsall:r"
ALERT_NEW = "g:alert:new"
ALERTS, ALERTS_R = "g:alerts", "g:alerts:r"
DEL_MENU = "g:del:menu"
DEL_ASK = "g:del:ask:"  # ต่อด้วย alert id
DEL_YES = "g:del:yes:"  # ต่อด้วย alert id
HOWTO = "g:howto"
FLOW = "g:af:"  # action:fid[:value]

ADMIN = "g:adm:"  # ok|no|rmask|rm:<chat_id>, list:<หน้า>

MAX_CALLBACK_BYTES = 64


def _b(text, data):
    assert len(data.encode("utf-8")) <= MAX_CALLBACK_BYTES, data
    return {"text": text, "callback_data": data}


def _kb(*rows):
    return {"inline_keyboard": [list(row) for row in rows]}


def _flow(action, fid, value=None):
    return FLOW + action + ":" + fid + (f":{value}" if value is not None else "")


def _fmt(value):
    return f"{value:g}"


def price():
    return _kb([_b("🔄 รีเฟรชราคา", PRICE_R)],
               [_b("📊 สรุปวันนี้", TODAY), _b("🔔 ตั้งแจ้งเตือน", ALERT_NEW)])


def today():
    return _kb([_b("🔄 อัปเดตสรุป", TODAY_R), _b("💰 ราคาล่าสุด", PRICE)])


def news(index, total):
    first = [_b("🔄 รีเฟรชข่าว", NEWS_R + str(index))]
    if total > 1:
        first.append(_b("⏭ ข่าวถัดไป", NEWS_R + str((index + 1) % total)))
    return _kb(first, [_b("📋 ดูข่าวทั้งหมด", NEWS_ALL)])


def news_empty():
    return _kb([_b("🔄 รีเฟรชข่าว", NEWS_R + "0")], [_b("🏠 เมนูหลัก", MENU)])


def news_all():
    return _kb([_b("🔄 รีเฟรชรายการ", NEWS_ALL_R), _b("⏭ ดูทีละข่าว", NEWS)])


def retry(data):
    return _kb([_b("🔄 ลองเชื่อมต่อใหม่", data)], [_b("🏠 เมนูหลัก", MENU)])


def main_menu():
    return _kb([_b("💰 ราคาทองคำล่าสุด", PRICE)],
               [_b("📊 สรุปตลาดวันนี้", TODAY)],
               [_b("📰 ข่าวเศรษฐกิจ", NEWS)],
               [_b("➕ ตั้งแจ้งเตือน", ALERT_NEW), _b("📋 รายการแจ้งเตือน", ALERTS)],
               [_b("🗑️ จัดการรายการ", DEL_MENU), _b("📖 วิธีใช้งาน", HOWTO)])


def howto():
    return _kb([_b("➕ ตั้งแจ้งเตือนเลย", ALERT_NEW)], [_b("🏠 เมนูหลัก", MENU)])


def menu_only():
    return _kb([_b("🏠 เมนูหลัก", MENU)])


def alerts(has_alerts):
    if not has_alerts:
        return _kb([_b("➕ ตั้งแจ้งเตือนราคา", ALERT_NEW)])
    return _kb([_b("➕ เพิ่มการแจ้งเตือน", ALERT_NEW), _b("🗑️ จัดการรายการ", DEL_MENU)],
               [_b("🔄 รีเฟรชรายการ", ALERTS_R)])


def delete_menu(alert_rows):
    """alert_rows: [(alert_id, label)]"""
    rows = [[_b(text, DEL_ASK + str(alert_id))] for alert_id, text in alert_rows]
    rows.append([_b("⬅️ กลับรายการ", ALERTS_R), _b("🏠 เมนูหลัก", MENU)])
    return _kb(*rows)


def delete_confirm(alert_id):
    return _kb([_b("✅ ยืนยันลบ", DEL_YES + str(alert_id))],
               [_b("❌ ยกเลิก", ALERTS_R)])


def after_delete():
    return _kb([_b("📋 ดูรายการแจ้งเตือน", ALERTS), _b("➕ ตั้งแจ้งเตือนใหม่", ALERT_NEW)])


def after_create():
    return _kb([_b("📋 ดูรายการแจ้งเตือน", ALERTS), _b("➕ ตั้งรายการใหม่", ALERT_NEW)])


def manage_only():
    return _kb([_b("🗑️ จัดการรายการ", DEL_MENU), _b("📋 ดูรายการ", ALERTS)])


def alert_usage():
    return _kb([_b("➕ ตั้งแจ้งเตือนด้วยปุ่ม", ALERT_NEW)], [_b("📖 วิธีใช้งาน", HOWTO)])


def triggered():
    return _kb([_b("➕ ตั้งแจ้งเตือนใหม่", ALERT_NEW), _b("📋 ดูรายการแจ้งเตือน", ALERTS)])


def near_notice():
    return _kb([_b("💰 ราคาล่าสุด", PRICE), _b("📋 ดูรายการแจ้งเตือน", ALERTS)])


def feed_issue():
    return _kb([_b("🔄 ตรวจราคาอีกครั้ง", PRICE)])


def feed_recovered():
    return _kb([_b("💰 ราคาล่าสุด", PRICE)])


def flow_cancel(fid):
    return _kb([_b("❌ ยกเลิก", _flow("cancel", fid))])


def flow_name(fid, editing=False):
    skip = "🚫 ไม่ใช้ชื่อ" if editing else "⏭ ข้าม"
    return _kb([_b("✏️ กำหนดชื่อ", _flow("name", fid)), _b(skip, _flow("skipname", fid))],
               [_b("❌ ยกเลิก", _flow("cancel", fid))])


def near_options(near_default):
    values = {0.0, 2.0, 3.0, 5.0}
    if 0 < near_default <= 1000:
        values.add(float(near_default))
    return sorted(values)


def flow_near(fid, near_default):
    buttons = []
    for value in near_options(near_default):
        label = f"{_fmt(value)} USD" + (" (ค่าเริ่มต้น)" if value == float(near_default) else "")
        buttons.append(_b(label, _flow("near", fid, _fmt(value))))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([_b("✏️ กำหนดเอง", _flow("nearcustom", fid))])
    rows.append([_b("❌ ยกเลิก", _flow("cancel", fid))])
    return _kb(*rows)


def flow_review(fid):
    return _kb([_b("✅ ยืนยันตั้งแจ้งเตือน", _flow("ok", fid))],
               [_b("✏️ แก้ไขข้อมูล", _flow("edit", fid)), _b("❌ ยกเลิก", _flow("cancel", fid))])


def flow_edit(fid):
    return _kb([_b("💲 ราคาเป้าหมาย", _flow("editprice", fid))],
               [_b("📝 ชื่อรายการ", _flow("editname", fid)), _b("🎯 NEAR", _flow("editnear", fid))],
               [_b("⬅️ กลับไปตรวจสอบ", _flow("back", fid))],
               [_b("❌ ยกเลิก", _flow("cancel", fid))])


def after_cancel():
    return _kb([_b("➕ ตั้งแจ้งเตือนใหม่", ALERT_NEW), _b("🏠 เมนูหลัก", MENU)])


def expired():
    return _kb([_b("➕ ตั้งแจ้งเตือนใหม่", ALERT_NEW), _b("🏠 เมนูหลัก", MENU)])


def access_request(chat_id):
    return _kb([_b("✅ อนุมัติ", f"{ADMIN}ok:{chat_id}"), _b("❌ ปฏิเสธ", f"{ADMIN}no:{chat_id}")])


def users(shown, page, pages):
    rows = []
    for user in shown:
        chat_id, name = user["chat_id"], (user["name"] or str(user["chat_id"]))[:30]
        if user["status"] == "approved":
            rows.append([_b(f"🗑️ ถอนสิทธิ์ {name}", f"{ADMIN}rmask:{chat_id}")])
        else:
            rows.append([_b(f"✅ อนุมัติ {name}", f"{ADMIN}ok:{chat_id}")])
    nav = []
    if page > 0:
        nav.append(_b("⬅️ ก่อนหน้า", f"{ADMIN}list:{page - 1}"))
    if page < pages - 1:
        nav.append(_b("ถัดไป ➡️", f"{ADMIN}list:{page + 1}"))
    if nav:
        rows.append(nav)
    return _kb(*rows)


def access_remove(chat_id):
    return _kb([_b("✅ ยืนยันถอนสิทธิ์", f"{ADMIN}rm:{chat_id}")], [_b("⬅️ กลับ", f"{ADMIN}list:0")])


def users_link():
    return _kb([_b("👥 รายชื่อผู้ใช้", f"{ADMIN}list:0")])


def all_callback_data(markup):
    """ใช้ในเทสต์"""
    return [b["callback_data"] for row in markup["inline_keyboard"] for b in row]
