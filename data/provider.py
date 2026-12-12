# ชนิดข้อมูลกลางของแหล่งราคา
from dataclasses import dataclass


class ProviderError(Exception):
    pass


@dataclass(frozen=True)
class Tick:
    symbol: str
    bid: float  # ใช้ bid ให้ตรงกับเส้นกราฟ MT5
    ask: float
    time_msc: int

    @property
    def spread(self) -> float:
        return self.ask - self.bid


@dataclass(frozen=True)
class Bar:
    open_time: int
    open: float
    high: float
    low: float
    close: float
