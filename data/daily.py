# สรุปข้อมูลจากแท่งรายวัน
from dataclasses import dataclass

MIN_BARS = 4  # ปิดแล้ว 3 แท่ง + วันนี้


@dataclass(frozen=True)
class DailySummary:
    today_open: float
    today_high: float
    today_low: float
    current: float
    yesterday_high: float
    yesterday_low: float
    yesterday_close: float
    trend: str

    @property
    def change_from_open(self) -> float:
        return self.current - self.today_open

    @property
    def change_pct(self):
        return None if self.today_open == 0 else self.change_from_open / self.today_open * 100

    @property
    def vs_yesterday(self) -> str:
        if self.current > self.yesterday_high:
            return "above"
        if self.current < self.yesterday_low:
            return "below"
        return "inside"


def trend_from_bars(completed):
    """High/Low สูงขึ้นติดกัน 3 แท่ง = ขาขึ้น ต่ำลง = ขาลง"""
    a, b, c = completed[-3:]
    if a.high < b.high < c.high and a.low < b.low < c.low:
        return "up"
    if a.high > b.high > c.high and a.low > b.low > c.low:
        return "down"
    return "sideways"


def summarize(bars):
    """bars เรียงเก่าไปใหม่ แท่งสุดท้ายคือวันนี้"""
    if bars is None or len(bars) < MIN_BARS:
        return None
    today = bars[-1]
    yesterday = bars[-2]
    return DailySummary(
        today_open=today.open, today_high=today.high, today_low=today.low, current=today.close,
        yesterday_high=yesterday.high, yesterday_low=yesterday.low, yesterday_close=yesterday.close,
        trend=trend_from_bars(bars[:-1]),
    )
