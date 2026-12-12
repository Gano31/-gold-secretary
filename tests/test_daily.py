from data.daily import summarize, trend_from_bars
from tests.helpers import bar


def bars(*rows):
    return [bar(i, *r) for i, r in enumerate(rows)]


def test_uptrend_downtrend_sideways():
    up = bars((1, 10, 1, 5), (2, 11, 2, 6), (3, 12, 3, 7))
    down = bars((1, 12, 7, 5), (2, 11, 6, 5), (3, 10, 5, 4))
    mixed = bars((1, 10, 5, 5), (2, 12, 4, 6), (3, 11, 5, 5))
    assert trend_from_bars(up) == "up"
    assert trend_from_bars(down) == "down"
    assert trend_from_bars(mixed) == "sideways"


def test_summarize_picks_today_and_yesterday():
    data = bars((3400, 3420, 3390, 3410), (3410, 3440, 3400, 3430), (3430, 3460, 3420, 3450),
                (3450, 3480, 3440, 3470))
    s = summarize(data)
    assert s.today_open == 3450 and s.current == 3470 and s.change_from_open == 20
    assert s.yesterday_high == 3460 and s.yesterday_low == 3420 and s.yesterday_close == 3450
    assert s.trend == "up"


def test_not_enough_bars():
    assert summarize(bars((1, 2, 0, 1), (1, 2, 0, 1), (1, 2, 0, 1))) is None
    assert summarize(None) is None
