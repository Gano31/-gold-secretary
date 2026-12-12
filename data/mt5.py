# ดึงราคาจาก MT5 (Windows เท่านั้น)
import threading
import time

from data.provider import Bar, ProviderError, Tick

try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None


class MT5Provider:
    def __init__(self, symbol, path=None, login=None, password=None, server=None):
        self.symbol = symbol
        self._init_kwargs = {}
        if path:
            self._init_kwargs["path"] = path
        if login or password or server:
            if not (login and password and server):
                raise ProviderError("ถ้าระบุบัญชี ต้องใส่ MT5_LOGIN, MT5_PASSWORD, MT5_SERVER ให้ครบทั้ง 3 ช่อง")
            self._init_kwargs.update(login=login, password=password, server=server)

        self._connected = False
        self._last_time_msc = None
        self._last_change_at = None
        # ใช้ร่วมกันสองเธรด
        self._lock = threading.RLock()

    def connect(self):
        with self._lock:
            if mt5 is None:
                raise ProviderError("ไม่พบไลบรารี MetaTrader5 (ต้องใช้บน Windows: pip install MetaTrader5)")
            if not mt5.initialize(**self._init_kwargs):
                raise ProviderError(f"เชื่อมต่อ MT5 ไม่สำเร็จ: {mt5.last_error()}")
            if mt5.symbol_info(self.symbol) is None:
                self.shutdown()
                raise ProviderError(f"ไม่พบสัญลักษณ์ '{self.symbol}' ในโบรกเกอร์นี้ (เช็กชื่อใน Market Watch)")
            if not mt5.symbol_select(self.symbol, True):
                self.shutdown()
                raise ProviderError(f"เปิดสัญลักษณ์ '{self.symbol}' ไม่สำเร็จ: {mt5.last_error()}")
            self._connected = True
            self._last_time_msc = None
            self._last_change_at = None

    def shutdown(self):
        with self._lock:
            if mt5 is not None:
                mt5.shutdown()
            self._connected = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.shutdown()

    def terminal_info(self):
        with self._lock:
            info = mt5.terminal_info()
            sym = mt5.symbol_info(self.symbol)
            return {
                "company": getattr(info, "company", None),
                "connected_to_broker": getattr(info, "connected", None),
                "symbol": self.symbol,
                "digits": getattr(sym, "digits", None),
            }

    def get_tick(self) -> Tick:
        with self._lock:
            if not self._connected:
                raise ProviderError("ยังไม่ได้เชื่อมต่อ MT5")
            raw = mt5.symbol_info_tick(self.symbol)
            if raw is None:
                raise ProviderError(f"อ่านราคา {self.symbol} ไม่ได้: {mt5.last_error()}")
            tick = Tick(symbol=self.symbol, bid=raw.bid, ask=raw.ask, time_msc=raw.time_msc)
            # ใช้นาฬิกาเครื่อง เพราะเวลาโบรกเกอร์ไม่ใช่ UTC
            if tick.time_msc != self._last_time_msc:
                self._last_time_msc = tick.time_msc
                self._last_change_at = time.monotonic()
            return tick

    def seconds_since_new_tick(self):
        with self._lock:
            if self._last_change_at is None:
                return None
            return time.monotonic() - self._last_change_at

    def get_daily_bars(self, count):
        """แท่งสุดท้ายคือวันนี้ (ตามเวลาโบรกเกอร์)"""
        with self._lock:
            if not self._connected:
                raise ProviderError("ยังไม่ได้เชื่อมต่อ MT5")
            rates = mt5.copy_rates_from_pos(self.symbol, mt5.TIMEFRAME_D1, 0, count)
            if rates is None or len(rates) == 0:
                raise ProviderError(f"อ่านแท่งเทียนรายวันของ {self.symbol} ไม่ได้: {mt5.last_error()}")
            return [Bar(int(r["time"]), float(r["open"]), float(r["high"]),
                        float(r["low"]), float(r["close"])) for r in rates]
