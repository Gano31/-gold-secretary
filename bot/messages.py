# ข้อความทั้งหมดของบอท (Telegram HTML) ค่าจากภายนอกต้องผ่าน _e()
import html

LINE = "━━━━━━━━━━━━━━"
DISCLAIMER_SHORT = "⚠️ ข้อมูลอ้างอิง ไม่ใช่สัญญาณซื้อขาย"


def _e(value):
    return html.escape(str(value), quote=False)


def fmt_price(x):
    return f"{x:,.2f}"


def _usd(x):
    return f"{x:,.2f} USD"


def _label(label):
    return f" ({_e(label)})" if label else ""


def _name(label):
    return _e(label) if label else "—"


def _money(x):
    return f"${x:,.2f}"


def _signed_money(x):
    return f"{'+' if x >= 0 else '-'}{_money(abs(x))}"


def _head(icon, title, badge=""):
    head = f"{icon} <b>GRANITE | {title}</b>"
    return f"{head}   {badge}" if badge else head


def _near_line(near):
    return _usd(near) if near > 0 else "0.00 USD (แจ้งเมื่อถึงราคาโดยตรง)"


def _duration(seconds):
    """14912 -> 4 ชม. 8 นาที"""
    s = int(seconds)
    if s < 60:
        return f"{s} วินาที"
    minutes = s // 60
    if minutes < 60:
        return f"{minutes} นาที"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} ชม. {minutes} นาที"
    days, hours = divmod(hours, 24)
    return f"{days} วัน {hours} ชม."


def help_text(near_default):
    near = _usd(near_default) if near_default > 0 else "ปิด"
    return "\n".join([
        "🥇 <b>GRANITE GOLD MONITOR</b>",
        "<b>ยินดีต้อนรับสู่ GRANITE</b>",
        "<i>ระบบติดตามราคาทองคำ XAUUSD และแจ้งเตือนราคาอัตโนมัติ</i>",
        LINE,
        "📊 <b>ข้อมูลตลาด</b>",
        "💰 ราคาทองคำล่าสุด — Bid / Ask / Spread",
        "📈 สรุปตลาดวันนี้ — ราคาเปิด, High / Low, แนวโน้ม",
        "📰 ข่าวเศรษฐกิจ — ข่าวสำคัญและตัวเลขเศรษฐกิจ",
        "",
        "🔔 <b>ระบบแจ้งเตือน</b>",
        "➕ ตั้งแจ้งเตือนราคา — ตอบทีละขั้นด้วยปุ่ม ไม่ต้องจำคำสั่ง",
        "📋 รายการแจ้งเตือนของฉัน — ตรวจสอบและลบ Alert",
        LINE,
        "📖 <b>คำสั่งที่ใช้ได้</b>",
        "/price — ราคาล่าสุด",
        "/today — สรุปวันนี้",
        "/news — ข่าวเศรษฐกิจ",
        "/latest — ตัวเลข CPI / NFP ล่าสุด",
        "/alert — ตั้งแจ้งเตือน (ตอบด้วยปุ่ม)",
        "/alerts — ดูรายการแจ้งเตือน",
        "/delete — ลบรายการ",
        "/cancel — ยกเลิกการตั้งค่าที่ค้างอยู่",
        "/help — เมนูนี้",
        "",
        f"<i>NEAR ค่าเริ่มต้น {near} · แจ้งเตือนแต่ละรายการแจ้งครั้งเดียวแล้วปิดตัวเอง</i>",
        f"<i>{DISCLAIMER_SHORT}</i>",
    ])


def how_to(near_default):
    near = _usd(near_default) if near_default > 0 else "ปิด"
    return "\n".join([
        _head("📖", "HOW TO USE"),
        LINE,
        "<b>ตั้งแจ้งเตือนด้วยปุ่ม (แนะนำ)</b>",
        "1️⃣ กด ➕ ตั้งแจ้งเตือน แล้วพิมพ์ราคาเป้าหมาย เช่น <code>3500</code>",
        "2️⃣ ตั้งชื่อรายการ (ข้ามได้) เช่น แนวรับ, แนวต้าน",
        "3️⃣ เลือก NEAR = ระยะที่ให้เตือนล่วงหน้า",
        "4️⃣ ตรวจสอบ แล้วกดยืนยัน (ยังไม่บันทึกจนกว่าจะยืนยัน)",
        "",
        "<b>NEAR คืออะไร</b>",
        "0 USD = แจ้งเมื่อราคาถึงเป้าหมายเท่านั้น",
        "3 USD = แจ้งล่วงหน้าเมื่อราคาห่างจากเป้าหมายไม่เกิน 3 USD แล้วแจ้งอีกครั้งเมื่อถึงเป้าหมาย",
        f"ค่าเริ่มต้นตอนนี้ {near}",
        "",
        "<b>พิมพ์คำสั่งเองแบบเดิมก็ได้</b>",
        "<code>/alert 3500</code>",
        "<code>/alert 3500 แนวรับ</code>",
        "<code>/alert 3500 near=3 แนวรับ</code>",
        "<code>/delete 2</code> (ลบเลข 2 ทันที)",
        "",
        "แจ้งเตือนแต่ละอันแจ้งครั้งเดียวแล้วปิดตัวเอง ตั้งใหม่ได้ทุกเมื่อ",
        f"<i>{DISCLAIMER_SHORT}</i>",
    ])


def alert_usage(error=""):
    head = f"❌ <b>{_e(error)}</b>\n\n" if error else ""
    return head + "\n".join([
        "<b>วิธีตั้งแจ้งเตือนแบบพิมพ์คำสั่ง</b>",
        "<code>/alert 3500</code>",
        "<code>/alert 3500 แนวรับ</code>",
        "<code>/alert 3500 near=3 แนวรับ</code>",
        "(near = เตือนล่วงหน้าเมื่อห่างไม่เกินกี่ดอลลาร์ near=0 คือปิด)",
        "หรือกดปุ่มด้านล่างเพื่อตั้งแบบถามตอบ",
    ])


def flow_ask_price(price=None):
    lines = [_head("🔔", "CREATE PRICE ALERT"), LINE,
             "ตั้งแจ้งเตือนราคาทองคำ <b>XAUUSD</b>", "",
             "กรุณาพิมพ์ราคาเป้าหมายที่ต้องการแจ้งเตือน", "",
             "ตัวอย่าง: <code>3500</code> หรือ <code>3500.50</code>"]
    if price is not None:
        lines.append(f"ราคาตอนนี้: <b>{fmt_price(price)}</b>")
    lines += ["", "สถานะ: ⌨️ <b>รอกรอกราคา</b>"]
    return "\n".join(lines)


def flow_bad_price():
    return "\n".join([_head("🔔", "CREATE PRICE ALERT"), LINE,
                      "❌ <b>ราคาไม่ถูกต้อง</b>",
                      "ต้องเป็นตัวเลขที่มากกว่า 0 และน้อยกว่า 100,000",
                      "ตัวอย่าง: <code>3500</code> หรือ <code>3500.50</code>",
                      "", "กรุณาพิมพ์ราคาใหม่อีกครั้ง"])


def flow_ask_name(price):
    return "\n".join([
        "📝 <b>ตั้งชื่อรายการแจ้งเตือน</b>", LINE,
        f"ราคาเป้าหมาย: <b>{_usd(price)}</b>", "",
        "ต้องการกำหนดชื่อให้รายการนี้หรือไม่?", "",
        "ตัวอย่าง: แนวรับ, แนวต้าน, ราคาสำคัญ"])


def flow_ask_name_text():
    return "\n".join(["✏️ <b>พิมพ์ชื่อรายการ</b>", LINE,
                      "พิมพ์ชื่อที่ต้องการได้เลย (ไม่เกิน 40 ตัวอักษร)",
                      "ตัวอย่าง: แนวรับ", "", "สถานะ: ⌨️ <b>รอกรอกชื่อ</b>"])


def flow_bad_name(reason):
    return "\n".join(["✏️ <b>พิมพ์ชื่อรายการ</b>", LINE, f"❌ <b>{_e(reason)}</b>",
                      "กรุณาพิมพ์ชื่อใหม่อีกครั้ง (ไม่เกิน 40 ตัวอักษร)"])


def flow_ask_near():
    return "\n".join([
        "🎯 <b>เลือกระยะการแจ้งเตือน</b>", LINE,
        "ต้องการให้ระบบแจ้งเตือนก่อนถึงราคาเป้าหมายเป็นระยะเท่าไร?", "",
        "• 0 USD = แจ้งเมื่อถึงราคาเป้าหมายโดยตรง",
        "• ตัวเลขอื่น = แจ้งล่วงหน้าเมื่อห่างจากเป้าหมายไม่เกินระยะนั้น"])


def flow_ask_near_text():
    return "\n".join(["✏️ <b>กำหนดระยะ NEAR เอง</b>", LINE,
                      "พิมพ์ตัวเลขเป็น USD ระหว่าง 0 ถึง 1000",
                      "ตัวอย่าง: <code>1.5</code>", "", "สถานะ: ⌨️ <b>รอกรอกค่า NEAR</b>"])


def flow_bad_near():
    return "\n".join(["✏️ <b>กำหนดระยะ NEAR เอง</b>", LINE,
                      "❌ <b>ค่า NEAR ไม่ถูกต้อง</b>",
                      "ต้องเป็นตัวเลข 0-1000 (ดอลลาร์)", "", "กรุณาพิมพ์ใหม่อีกครั้ง"])


def _review_lines(price, label, near):
    return [f"ราคาเป้าหมาย: <b>{_usd(price)}</b>",
            f"ชื่อรายการ: {_name(label)}",
            f"NEAR: <b>{_near_line(near)}</b>"]


def flow_review(price, label, near):
    return "\n".join([_head("📋", "REVIEW ALERT"), LINE] + _review_lines(price, label, near) +
                     [LINE, "กรุณาตรวจสอบข้อมูลก่อนยืนยัน", "<i>ยังไม่มีการบันทึกจนกว่าจะกดยืนยัน</i>"])


def flow_confirm_failed(error_html, price, label, near):
    """error_html ต้อง escape มาแล้ว"""
    return "\n".join([_head("📋", "REVIEW ALERT"), LINE, error_html, LINE] +
                     _review_lines(price, label, near) + ["", "<i>ยังไม่ได้บันทึกรายการนี้</i>"])


def flow_save_failed():
    return "❌ <b>ไม่สามารถบันทึกแจ้งเตือนได้</b>\nเกิดข้อผิดพลาดภายในระบบ ลองกดยืนยันอีกครั้ง (รายละเอียดอยู่ใน log)"


def flow_edit_menu(price, label, near):
    return "\n".join(["✏️ <b>เลือกข้อมูลที่ต้องการแก้ไข</b>", LINE] + _review_lines(price, label, near))


def flow_cancelled():
    return "\n".join([_head("❌", "CANCELLED"), LINE, "ยกเลิกการตั้งแจ้งเตือนแล้ว",
                      "<i>ยังไม่มีการบันทึกรายการใดๆ</i>"])


def flow_nothing_to_cancel():
    return "ไม่มีการตั้งค่าที่กำลังทำอยู่ให้ยกเลิก"


def flow_expired():
    return "\n".join([_head("⏱", "SESSION EXPIRED"), LINE,
                      "ปุ่มนี้หมดอายุแล้ว หรือขั้นตอนตั้งแจ้งเตือนถูกยกเลิกไปแล้ว",
                      "<i>ยังไม่มีการบันทึกรายการ กดปุ่มด้านล่างเพื่อเริ่มใหม่</i>"])


def flow_hint(step_prompt):
    return f"💡 กรุณาเลือกจากปุ่มด้านล่าง\n\n{step_prompt}"


def alert_set(alert_id, level, side, near_dollars, near_already_inside, label, price, warning=""):
    diff = abs(level - price)
    where = "เหนือ" if side == "up" else "ใต้"
    goes = "ขึ้นถึง" if side == "up" else "ลงถึง"
    lines = [
        _head("✅", "ALERT CREATED"),
        "<b>ตั้งแจ้งเตือนสำเร็จ!</b>",
        LINE,
        f"🆔 ALERT <b>#{alert_id}</b>",
        f"🎯 ราคาเป้าหมาย: <b>{_usd(level)}</b>",
        f"📝 ชื่อรายการ: {_name(label)}",
        f"⏳ NEAR: {_near_line(near_dollars)}",
        "สถานะ: 🟢 <b>ACTIVE</b>",
        LINE,
        f"ราคาตอนนี้ {fmt_price(price)} · ระดับอยู่{where}ราคาปัจจุบัน {_money(diff)}",
        f"จะแจ้งเมื่อราคา{goes}ระดับนี้ (แจ้งครั้งเดียว)",
    ]
    if near_dollars > 0 and near_already_inside:
        lines.append("ตอนนี้ราคาอยู่ในระยะเตือนล่วงหน้าแล้ว จึงข้ามเตือนล่วงหน้า จะแจ้งตอนถึงระดับเลย")
    if warning:
        lines += ["", warning]
    return "\n".join(lines)


def alert_near(alert, price):
    return "\n".join([
        _head("⏳", "NEAR ALERT"),
        f"ใกล้ถึง <b>{fmt_price(alert.level)}</b>{_label(alert.label)} · #{alert.id}",
        f"ราคาตอนนี้ <b>{fmt_price(price)}</b> · ห่าง {_money(abs(alert.level - price))}",
    ])


def alert_hit(alert, price):
    return "\n".join([
        _head("🔔", "PRICE NOTIFICATION"),
        "🎯 <b>ราคาเข้าเงื่อนไขแล้ว!</b>",
        "<b>XAUUSD</b>",
        LINE,
        f"ราคาเป้าหมาย: <b>{_usd(alert.level)}</b>",
        f"ชื่อรายการ: {_name(alert.label)}",
        f"ราคา ณ เวลาที่ตรวจพบ: <b>{_usd(price)}</b>",
        f"รายการ: #{alert.id}",
        "",
        "สถานะ: ✅ <b>TRIGGERED</b>",
        "<i>ระบบตรวจพบว่าราคาถึงระดับที่ตั้งไว้ และปิดรายการนี้แล้ว (แจ้งครั้งเดียว)</i>",
    ])


def alerts_list(alerts, price=None):
    """price ใช้คำนวณระยะห่าง (ไม่มีก็ได้)"""
    if not alerts:
        return "\n".join([_head("🔔", "MY ALERTS"), LINE,
                          "<b>คุณยังไม่มีรายการแจ้งเตือน</b>",
                          "ยังไม่ได้ตั้งแจ้งเตือนราคา XAUUSD",
                          "<i>สามารถตั้งราคาเป้าหมายได้ทุกเมื่อ</i>"])
    lines = [_head("🔔", "MY ALERTS", f"({len(alerts)})"), LINE]
    for a in alerts:
        arrow = "▲" if a.side == "up" else "▼"
        lines.append(f"<b>#{a.id}</b> {arrow} <code>{fmt_price(a.level)}</code> USD{_label(a.label)}")
        parts = []
        if price is not None:
            parts.append(f"ห่าง {_signed_money(a.level - price)}")
        if a.near_dollars > 0:
            parts.append(f"NEAR {_usd(a.near_dollars)}" + (" (ส่งแล้ว)" if a.near_sent else ""))
        else:
            parts.append("ไม่เตือนล่วงหน้า")
        parts.append("🟢 ACTIVE")
        lines.append("   ↳ " + " · ".join(parts))
    if price is not None:
        lines += [LINE, f"ราคาตอนนี้ <b>{fmt_price(price)}</b>"]
    return "\n".join(lines)


def delete_menu(alerts):
    return "\n".join([_head("🗑️", "DELETE ALERT"), LINE,
                      f"เลือกรายการที่ต้องการลบ ({len(alerts)} รายการ)",
                      "<i>จะมีหน้ายืนยันก่อนลบทุกครั้ง</i>"])


def delete_menu_button(alert):
    arrow = "▲" if alert.side == "up" else "▼"
    name = f" {alert.label}" if alert.label else ""
    return f"#{alert.id} {arrow} {fmt_price(alert.level)}{name}"[:60]


def delete_confirm(alert):
    return "\n".join([
        _head("🗑️", "DELETE ALERT"),
        "คุณกำลังจะลบรายการนี้",
        LINE,
        f"<b>ALERT #{alert.id}</b>",
        f"ชื่อ: {_name(alert.label)}",
        f"ราคา: <b>{_usd(alert.level)}</b>",
        "",
        "⚠️ <b>รายการนี้จะไม่ส่งการแจ้งเตือนอีกหลังลบสำเร็จ</b>",
    ])


def deleted(alert_id):
    return "\n".join([_head("🗑️", "ALERT DELETED"), f"ลบแจ้งเตือน #{alert_id} แล้ว",
                      "<i>รายการนี้จะไม่ส่งการแจ้งเตือนอีก</i>"])


def delete_not_found(alert_id):
    return (f"ไม่พบแจ้งเตือน #{alert_id} ที่ใช้งานอยู่ "
            "(อาจถูกลบหรือแจ้งเตือนไปแล้ว ดูรายการล่าสุดได้ที่ /alerts)")


def delete_usage():
    return "ใช้แบบนี้: <code>/delete 2</code> (ดูเลขจาก /alerts) หรือพิมพ์ /delete เปล่าๆ เพื่อเลือกจากปุ่ม"


def too_many_alerts(limit):
    return f"ตั้งแจ้งเตือนได้สูงสุด {limit} อัน ลบอันเก่าก่อน (กด 🗑️ จัดการรายการ หรือใช้ /delete)"


def level_equals_price(price):
    return (f"ระดับนี้เท่ากับราคาปัจจุบัน ({fmt_price(price)}) อยู่แล้ว "
            "ตั้งระดับที่ต่างจากราคาตอนนี้แทน")


def cannot_read_price(reason):
    return f"❌ อ่านราคาจาก MT5 ไม่ได้ตอนนี้ จึงยังไม่ตั้งแจ้งเตือน ({_e(reason)})"


def stale_warning(idle_seconds):
    return (f"⚠️ ราคานิ่งมา {_duration(idle_seconds)} แล้ว (ตลาดอาจปิด) ใช้ราคาล่าสุดเป็นจุดอ้างอิง "
            "ถ้าเปิดตลาดแล้วราคากระโดดข้ามระดับนี้ ระบบก็ยังแจ้งเตือน")


def price_status(tick, idle_seconds, stale_after, checked_at=None):
    """ขึ้น LIVE เฉพาะเมื่อมี tick ใหม่จริง"""
    fresh = idle_seconds is not None and idle_seconds <= stale_after
    if fresh:
        badge, status = "🟢 LIVE", "🟢 <b>ราคากำลังอัปเดต</b>"
    elif idle_seconds is None:
        badge, status = "⚪ UNKNOWN", "⚪ <b>ไม่ทราบสถานะการอัปเดตราคา</b>"
    else:
        badge = "🔴 STALE"
        status = (f"🔴 <b>ไม่มี tick ใหม่มา {_duration(idle_seconds)}</b>\n"
                  "ตลาดอาจปิดหรือการเชื่อมต่อมีปัญหา · ตัวเลขด้านบนคือราคาล่าสุดที่เห็น ไม่ใช่ราคาสด")
    lines = [
        _head("🥇", "GOLD PRICE", badge),
        LINE,
        f"<b>{fmt_price(tick.bid)} USD</b>",
        f"<i>{_e(tick.symbol)} • GOLD SPOT</i>",
        LINE,
        f"BID  <code>{fmt_price(tick.bid)}</code>     ASK  <code>{fmt_price(tick.ask)}</code>",
        f"SPREAD  <b>{_money(tick.spread)}</b>",
        LINE,
        status,
    ]
    if checked_at:
        lines.append(f"🕒 ดึงข้อมูลเมื่อ {_e(checked_at)} น.")
    lines.append("<i>ข้อมูลอ้างอิงจากระบบ GRANITE</i>")
    return "\n".join(lines)


def price_unavailable(reason):
    return "\n".join([_head("⚠️", "DATA CONNECTION"), "🔴 <b>CONNECTION ERROR</b>", LINE,
                      "<b>ไม่สามารถดึงข้อมูลราคาทองคำได้</b>",
                      "ระบบไม่สามารถรับข้อมูลจากแหล่งราคาได้ในขณะนี้ กรุณาลองใหม่อีกครั้ง",
                      f"สาเหตุ: {_e(reason)}", "",
                      "<i>จะไม่แสดงราคาล่าสุดเป็น Real-time หากข้อมูลไม่สามารถอัปเดตได้</i>"])


def feed_down(reason):
    return "\n".join([_head("⚠️", "DATA CONNECTION"), "🔴 <b>CONNECTION ERROR</b>", LINE,
                      "<b>หยุดเฝ้าชั่วคราว: ติดต่อ MT5 ไม่ได้</b>",
                      f"สาเหตุ: {_e(reason)}",
                      "ระหว่างนี้จะไม่มีแจ้งเตือนราคา ระบบจะลองเชื่อมต่อใหม่ และแจ้งอีกครั้งเมื่อกลับมา"])


def feed_stale(idle_seconds):
    return "\n".join([_head("⚠️", "DATA CONNECTION"), "🟠 <b>STALE</b>", LINE,
                      f"<b>ราคาหยุดอัปเดต {_duration(idle_seconds)} แล้ว</b>",
                      "อาจเป็นตลาดปิดหรือการเชื่อมต่อมีปัญหา ระบบจะแจ้งอีกครั้งเมื่อราคากลับมา",
                      "ถ้าราคากระโดดข้ามระดับที่ตั้งไว้ตอนเปิดตลาด ระบบยังแจ้งเตือนตามปกติ"])


def feed_recovered():
    return "\n".join([_head("✅", "DATA CONNECTION"), "🟢 <b>ราคากลับมาแล้ว</b>", "เฝ้าต่อตามปกติ"])


_TREND_BADGE = {"up": "UPTREND / ขาขึ้น", "down": "DOWNTREND / ขาลง", "sideways": "SIDEWAYS / แกว่งตัว"}
_TREND_TH = {
    "up": "ขาขึ้น (High และ Low สูงขึ้นทุกวันใน 3 วันที่ปิดแล้ว)",
    "down": "ขาลง (High และ Low ต่ำลงทุกวันใน 3 วันที่ปิดแล้ว)",
    "sideways": "ไม่ชัดเจน/แกว่งตัว (ไม่เข้ากฎขาขึ้นหรือขาลงใน 3 วันที่ปิดแล้ว)",
}
_POSITION_TH = {
    "above": "ราคาอยู่เหนือ High เมื่อวาน",
    "inside": "ราคาอยู่ในกรอบ High-Low เมื่อวาน",
    "below": "ราคาอยู่ต่ำกว่า Low เมื่อวาน",
}


def daily_summary(s, symbol):
    pct = s.change_pct
    pct_text = f" ({pct:+.2f}%)" if pct is not None else ""
    move = "🟢" if s.change_from_open >= 0 else "🔴"
    return "\n".join([
        _head("📊", "DAILY GOLD REPORT"),
        f"<i>{_e(symbol)} • สรุปวันนี้ (วันตามเวลาโบรกเกอร์)</i>",
        LINE,
        "ราคาเปิด → ราคาปัจจุบัน",
        f"<code>{fmt_price(s.today_open)}</code> → <b>{fmt_price(s.current)}</b>",
        f"{move} <b>{_signed_money(s.change_from_open)}</b>{pct_text}",
        LINE,
        "📈 <b>สถิติวันนี้</b>",
        f"DAY HIGH   <code>{fmt_price(s.today_high)}</code>",
        f"DAY LOW    <code>{fmt_price(s.today_low)}</code>",
        LINE,
        "🗓 <b>สถิติเมื่อวาน</b>",
        f"High    <code>{fmt_price(s.yesterday_high)}</code>",
        f"Low     <code>{fmt_price(s.yesterday_low)}</code>",
        f"Close   <code>{fmt_price(s.yesterday_close)}</code>",
        LINE,
        "🔎 <b>MARKET CONDITION</b>",
        f"<b>{_TREND_BADGE[s.trend]}</b>",
        f"📈 เทรนด์: {_TREND_TH[s.trend]}",
        f"📍 {_POSITION_TH[s.vs_yesterday]}",
        "",
        DISCLAIMER_SHORT,
    ])


def daily_not_enough():
    return "\n".join([_head("📊", "DAILY GOLD REPORT"), LINE,
                      "<b>ข้อมูลแท่งเทียนรายวันยังไม่พอสรุป</b>",
                      "ต้องมีอย่างน้อย 4 วัน ลองเปิดกราฟรายวันของทองใน MT5 ให้โหลดข้อมูลก่อน แล้วกดลองใหม่"])


def daily_unavailable(reason):
    return "\n".join([_head("⚠️", "DATA CONNECTION"), "🔴 <b>CONNECTION ERROR</b>", LINE,
                      "<b>ไม่สามารถดึงข้อมูลรายวันได้</b>",
                      "ระบบอ่านข้อมูลรายวันจาก MT5 ไม่ได้ในขณะนี้ กรุณาลองใหม่อีกครั้ง",
                      f"สาเหตุ: {_e(reason)}"])


_IMPACT_TH = {"high": "🔴 สูง", "medium": "🟠 กลาง", "low": "🟡 ต่ำ"}
_IMPACT_BADGE = {"high": "🔴 HIGH IMPACT", "medium": "🟠 MEDIUM IMPACT", "low": "🟡 LOW IMPACT"}


def _num(value, unit):
    if value is None:
        return "—"
    if unit != "%":
        return f"{value:g}{unit}"
    text = f"{value:.2f}"
    return (text[:-1] if text.endswith("0") else text) + unit


def _countdown(seconds):
    s = int(seconds)
    if s < 60:
        return "ไม่ถึง 1 นาที"
    return _duration(s)


def _figures_line(item, with_actual=True):
    """คืน None ถ้าไม่มีตัวเลข"""
    show_actual = with_actual and (item.actual_supported or item.actual is not None)
    if item.forecast is None and item.previous is None and not show_actual:
        return None
    parts = [f"คาดการณ์ {_num(item.forecast, item.unit)}", f"ก่อนหน้า {_num(item.previous, item.unit)}"]
    if show_actual:
        parts.append(f"จริง {_num(item.actual, item.unit)}")
    return " | ".join(parts)


def _news_status(item):
    if item.actual is not None:
        if item.forecast is None:
            return "✅ ประกาศแล้ว"
        diff = round(item.actual - item.forecast, 2)
        if diff > 0:
            return f"✅ ประกาศแล้ว · ▲ สูงกว่าคาด {diff:+g}"
        if diff < 0:
            return f"✅ ประกาศแล้ว · ▼ ต่ำกว่าคาด {diff:+g}"
        return "✅ ประกาศแล้ว · = ตรงตามคาด"
    if item.seconds_until > 0:
        return f"⏳ อีก {_countdown(item.seconds_until)}"
    if item.actual_supported:
        return "⏳ ประกาศแล้ว รอตัวเลขจริงจาก BLS (ระบบเช็กให้อัตโนมัติ)"
    return "✅ ประกาศแล้ว"


def news_card(item, position, total):
    lines = [
        _head("📰", "ECONOMIC NEWS", "🕐 THAI TIME"),
        f"<i>ข่าวที่ {position}/{total}</i>",
        LINE,
        f"<b>{_IMPACT_BADGE.get(item.impact, '⚪ IMPACT')}</b> · {_e(item.when)}",
        f"<b>{_e(item.title)}</b>",
        LINE,
        f"Forecast   <code>{_num(item.forecast, item.unit)}</code>",
        f"Previous   <code>{_num(item.previous, item.unit)}</code>",
    ]
    if item.actual_supported or item.actual is not None:
        lines.append(f"Actual     <code>{_num(item.actual, item.unit)}</code>")
    lines += [LINE, f"<b>{_news_status(item)}</b>"]
    if item.effect:
        lines.append(f"ผลต่อทอง: {_e(item.effect['gold'])}")
    return "\n".join(lines)


def _news_block(item):
    lines = [f"{_IMPACT_TH.get(item.impact, '⚪ -')} · {_e(item.when)}", f"<b>{_e(item.title)}</b>"]
    figures = _figures_line(item)
    if figures:
        lines.append(figures)
    lines.append(_news_status(item))
    return "\n".join(lines)


def _news_alert(icon, subtitle, title, thai_time, tpl, disclaimer, figures, code):
    # Telegram ปรับขนาดตัวอักษรไม่ได้ ใช้ตัวหนา/ตัวพิมพ์ใหญ่/กล่อง quote แบ่งระดับหัวข้อแทน
    badge = _IMPACT_BADGE.get(figures.impact, "") if figures is not None else ""
    lines = [_head(icon, "NEWS ALERT"), subtitle, LINE,
             f"🇺🇸 <b>{_e(code)}</b>   {badge}".rstrip(), _e(title), f"🕐 {_e(thai_time)}", ""]
    if figures is not None and (figures.forecast is not None or figures.previous is not None):
        lines += ["📊 <b>ตัวเลข</b>",
                  f"<blockquote>Forecast   <code>{_num(figures.forecast, figures.unit)}</code>\n"
                  f"Previous   <code>{_num(figures.previous, figures.unit)}</code></blockquote>"]
    # รวมทุกกรณีในกล่องเดียว กล่องแยกจะกว้างไม่เท่ากัน
    cases = "\n\n".join(f"<b>{_e(case)}</b>\n{_e(gold)}\n<i>{_e(why)}</i>" for case, gold, why in tpl["scenarios"])
    lines += ["🎯 <b>ผลต่อทอง</b>", f"<blockquote>{cases}</blockquote>", "",
              f"📌 {_e(tpl['note'])}", f"<i>{_e(disclaimer)}</i>"]
    return "\n".join(lines)


def news_day_before(title, thai_time, tpl, disclaimer, figures=None, code=""):
    return _news_alert("📅", "<i>ข่าวสำคัญภายใน 24 ชั่วโมง</i>", title, thai_time, tpl, disclaimer, figures, code)


def news_soon(title, thai_time, tpl, disclaimer, figures=None, code=""):
    return _news_alert("⏰", "<b>อีก 15 นาทีข่าวออก เตรียมตัว!</b>", title, thai_time, tpl, disclaimer, figures,
                       code)


def news_result(item, disclaimer):
    lines = [_head("📊", "NEWS RESULT"), f"<b>{_e(item.title)}</b>", f"{_e(item.when)} (เวลาไทย)", LINE,
             f"จริง <b>{_num(item.actual, item.unit)}</b>",
             f"คาดการณ์ {_num(item.forecast, item.unit)} | ก่อนหน้า {_num(item.previous, item.unit)}"]
    effect = item.effect
    if effect:
        diff = f" ({effect['diff']:+g})" if effect["diff"] else ""
        lines += [LINE, f"ผล: <b>{_e(effect['verdict'])}</b>{diff}", f"ผลต่อทอง: <b>{_e(effect['gold'])}</b>",
                  f"เพราะ{_e(effect['why'])}"]
        if item.forecast is None:
            lines.append("หมายเหตุ: ยังไม่มีค่าคาดการณ์ จึงเทียบกับครั้งก่อน")
    lines += ["ช่วงแรกราคาอาจสวิงสองทางก่อนเลือกทิศ", "", f"<i>{_e(disclaimer)}</i>"]
    return "\n".join(lines)


_MONTHS_TH = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


def latest_figures(rows):
    """rows: [(ชื่อ, snapshot หรือ None, หน่วย)]"""
    lines = [_head("📊", "LATEST DATA"), LINE]
    for title, snap, unit in rows:
        lines.append(f"<b>{_e(title)}</b>")
        if not snap:
            lines += ["ดึงข้อมูลจาก BLS ไม่ได้ ลองใหม่ภายหลัง", ""]
            continue
        lines += [f"เดือน {_MONTHS_TH[snap['month'] - 1]} {snap['year']}",
                  f"ล่าสุด <code>{_num(snap['actual'], unit)}</code> | ก่อนหน้า <code>{_num(snap['previous'], unit)}</code>",
                  ""]
    lines.append("<i>ที่มา: U.S. Bureau of Labor Statistics</i>")
    return "\n".join(lines)


def latest_unavailable():
    return "ยังไม่ได้ตั้งค่าแหล่งข้อมูล BLS"


def news_overview(items):
    if not items:
        return "\n".join([_head("📰", "ECONOMIC NEWS", "🕐 THAI TIME"), LINE,
                          "📭 <b>ไม่มีข่าวสำคัญ</b>",
                          "ยังไม่มีข่าวสำคัญในช่วง 14 วันข้างหน้า"])
    blocks = [f"{_head('📰', 'ECONOMIC NEWS', '🕐 THAI TIME')}\n{LINE}"]
    blocks += [_news_block(item) for item in items]
    return "\n\n".join(blocks)


def not_owner():
    return "บอทนี้เป็นส่วนตัว พิมพ์ /start เพื่อขอสิทธิ์ใช้งาน"


def _who(chat_id, name):
    return f"{_e(name) or 'ไม่มีชื่อ'} (<code>{chat_id}</code>)"


def access_waiting():
    return "⏳ ส่งคำขอใช้งานแล้ว รอแอดมินอนุมัติ"


def access_blocked():
    return "บัญชีนี้ไม่ได้รับสิทธิ์ใช้งาน"


def access_granted():
    return "✅ ได้รับอนุมัติแล้ว เริ่มใช้งานได้เลย"


def access_request(chat_id, name):
    return "\n".join([_head("👤", "ACCESS REQUEST"), _who(chat_id, name), "ขอใช้งานบอท"])


def access_decided(user, approved):
    result = "✅ อนุมัติ" if approved else "❌ ไม่ให้สิทธิ์"
    return f"{result}: {_who(user['chat_id'], user['name'])}"


def access_remove_confirm(user):
    return "\n".join([f"ถอนสิทธิ์ {_who(user['chat_id'], user['name'])} ?",
                      "แจ้งเตือนที่ผู้ใช้นี้ตั้งไว้จะถูกลบด้วย"])


def users_list(users, shown, page, pages):
    if not users:
        return "\n".join([_head("👥", "USERS"), "ยังไม่มีผู้ขอใช้งาน"])
    approved = sum(u["status"] == "approved" for u in users)
    pending = sum(u["status"] == "pending" for u in users)
    icons = {"pending": "⏳", "approved": "✅", "blocked": "⛔"}
    lines = [_head("👥", "USERS"), f"ใช้งานอยู่ {approved} · รออนุมัติ {pending} · หน้า {page + 1}/{pages}", LINE]
    lines += [f"{icons[u['status']]} {_who(u['chat_id'], u['name'])}" for u in shown]
    return "\n".join(lines)


def unknown_command():
    return "ไม่เข้าใจข้อความนี้ กดปุ่มเมนูด้านล่าง หรือพิมพ์ /help เพื่อดูวิธีใช้"


def internal_error():
    return "❌ <b>เกิดข้อผิดพลาดภายในระบบ</b>\nลองใหม่อีกครั้ง (รายละเอียดอยู่ใน log)"
