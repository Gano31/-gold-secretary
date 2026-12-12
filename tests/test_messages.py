import re
from datetime import datetime, timezone

from bot import messages
from data.daily import summarize
from data.provider import Tick
from services.news_calendar import NewsLine
from storage.db import Alert
from tests.helpers import bar

TICK = Tick("XAUUSD", 3786.31, 3786.54, 1)
ALERT = Alert(2, 1, 3800.0, "up", 2.0, False, "<b>แนว</b> & ต้าน", "active", 3700.0)
LINE = NewsLine("CPI <สหรัฐ>", "พฤ. 10 ธ.ค. 20:30 น.", "high", None, None, None, True, 400000.0)


def sample_messages():
    s = summarize([bar(0, 3400, 3420, 3390, 3410), bar(1, 3410, 3440, 3400, 3430),
                   bar(2, 3430, 3460, 3420, 3450), bar(3, 3450, 3480, 3440, 3470)])
    items = [messages.help_text(2.0), messages.how_to(0), messages.alert_usage("<x>"),
             messages.flow_ask_price(3500.0), messages.flow_bad_price(), messages.flow_ask_name(3500.0),
             messages.flow_ask_near(), messages.flow_review(3500.0, "<i>", 3.0), messages.flow_edit_menu(3500.0, "", 0.0),
             messages.flow_cancelled(), messages.flow_expired(), messages.alert_set(1, 3500.0, "down", 3.0, True, "&", 3522.5, "⚠️ x"),
             messages.alert_near(ALERT, 3799.0), messages.alert_hit(ALERT, 3801.0), messages.alerts_list([ALERT], 3790.0),
             messages.alerts_list([]), messages.delete_confirm(ALERT), messages.deleted(1), messages.delete_not_found(9),
             messages.price_status(TICK, 0.0, 60.0, "14:05:09"), messages.price_status(TICK, 500.0, 60.0),
             messages.price_unavailable("<boom>"), messages.feed_down("<boom>"), messages.feed_stale(90), messages.feed_recovered(),
             messages.daily_summary(s, "XAUUSD"), messages.daily_not_enough(), messages.daily_unavailable("<e>"),
             messages.news_card(LINE, 1, 3), messages.news_overview([LINE]), messages.news_overview([]),
             messages.cannot_read_price("<x>"), messages.internal_error(), messages.too_many_alerts(20)]
    return items


def test_every_message_is_telegram_html_safe():
    for text in sample_messages():
        assert len(text) < 4000
        for line in text.split("\n"):  # แท็กต้องปิดในบรรทัดเดียว
            for tag in ("b", "i", "code"):
                assert line.count(f"<{tag}>") == line.count(f"</{tag}>"), line
        stripped = re.sub(r"</?(b|i|code)>", "", text)
        assert "<" not in stripped and ">" not in stripped, text
        assert not re.search(r"&(?!amp;|lt;|gt;)", text), text


def test_user_text_is_escaped():
    assert "&lt;b&gt;แนว&lt;/b&gt; &amp; ต้าน" in messages.alert_hit(ALERT, 3801.0)
    assert "&lt;boom&gt;" in messages.price_unavailable("<boom>") and "<boom>" not in messages.feed_down("<boom>")
    assert "CPI &lt;สหรัฐ&gt;" in messages.news_card(LINE, 1, 1)


def test_live_badge_only_when_price_is_really_fresh():
    assert "LIVE" in messages.price_status(TICK, 0.0, 60.0) and "LIVE" in messages.price_status(TICK, 60.0, 60.0)
    assert "LIVE" not in messages.price_status(TICK, 61.0, 60.0) and "STALE" in messages.price_status(TICK, 61.0, 60.0)
    unknown = messages.price_status(TICK, None, 60.0)
    assert "LIVE" not in unknown and "ไม่ทราบสถานะ" in unknown
    assert "ราคากำลังอัปเดต" not in messages.price_status(TICK, 500.0, 60.0)


def test_price_card_shows_bid_ask_spread():
    text = messages.price_status(TICK, 0.0, 60.0, "14:05:09")
    for part in ("3,786.31 USD", "3,786.54", "SPREAD", "$0.23", "14:05:09"):
        assert part in text


def test_news_card_actual_row_only_when_supported():
    assert "Actual" in messages.news_card(LINE, 1, 1) and "Forecast   <code>—</code>" in messages.news_card(LINE, 1, 1)
    nfp = NewsLine("NFP", "ศ.", "high", None, None, None, False, 100.0)
    assert "Actual" not in messages.news_card(nfp, 1, 1)


def test_alert_trigger_has_required_fields_and_zero_near_wording():
    hit = messages.alert_hit(ALERT, 3801.0)
    for part in ("PRICE NOTIFICATION", "ราคาเข้าเงื่อนไขแล้ว", "3,800.00 USD", "3,801.00 USD", "TRIGGERED"):
        assert part in hit
    assert "แจ้งเมื่อถึงราคาโดยตรง" in messages.flow_review(3500.0, "", 0.0)
