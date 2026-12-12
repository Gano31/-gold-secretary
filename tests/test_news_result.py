from datetime import datetime, timedelta, timezone

from services import news_templates
from services.news_calendar import Event, NewsNotifier
from services.news_data import nfp_snapshot
from tests.helpers import Outbox, make_db

RELEASE = datetime(2026, 12, 10, 13, 30, tzinfo=timezone.utc)


class FakeBls:
    def __init__(self):
        self.actual, self.calls = None, 0

    def get(self, year, month, kind="CPI"):
        self.calls += 1
        return {"actual": self.actual, "previous": 2.9}


def make():
    db, outbox, bls = make_db(), Outbox(), FakeBls()
    db.register_chat(1)
    event = Event(id="cpi", type="CPI", title="CPI", time_utc=RELEASE, ref_year=2026, ref_month=11, forecast=3.0)
    return NewsNotifier(db, [event], outbox, data_provider=bls), outbox, bls


def test_result_is_sent_once_when_actual_arrives():
    notifier, outbox, bls = make()
    assert notifier.tick(RELEASE + timedelta(minutes=1)) == 0
    bls.actual = 3.2
    assert notifier.tick(RELEASE + timedelta(minutes=2)) == 1
    assert notifier.tick(RELEASE + timedelta(minutes=3)) == 0
    text = outbox.texts(1)[0]
    assert "จริง <b>3.2%</b>" in text and "สูงกว่าคาด" in text and "กดดันทอง" in text


def test_no_result_long_after_release():
    notifier, outbox, bls = make()
    bls.actual = 3.2
    assert notifier.tick(RELEASE + timedelta(hours=7)) == 0 and bls.calls == 0


def test_effect_direction():
    effect = news_templates.result_effect
    assert "กดดัน" in effect("NFP", 200, 150, None)["gold"]
    assert "หนุน" in effect("CPI", 2.8, 3.0, None)["gold"]
    assert "จำกัด" in effect("CPI", 3.0, 3.0, 2.5)["gold"]
    assert effect("CPI", 3.1, None, 2.9)["verdict"] == "สูงกว่าครั้งก่อน"
    assert effect("CPI", 3.1, None, None) is None and effect("OTHER", 1, 0, 0) is None


def test_nfp_change_from_employment_level():
    index = {(2026, 10): 160000.0, (2026, 11): 160120.0, (2026, 12): 160300.0}
    assert nfp_snapshot(index, 2026, 12) == {"actual": 180, "previous": 120}


def test_sample_result_message():
    notifier, outbox, bls = make()
    assert "NEWS RESULT" in notifier.sample_text(result=True)


def test_newsresult_command():
    from tests.helpers import make_bot
    bot = make_bot()[0]
    assert "NEWS RESULT" in bot.handle_message(1, "/newsresult")
