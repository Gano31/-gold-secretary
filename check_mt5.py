import time

import config
from data.mt5 import MT5Provider
from data.provider import ProviderError


def main():
    provider = MT5Provider(
        config.MT5_SYMBOL,
        path=config.MT5_PATH,
        login=config.MT5_LOGIN,
        password=config.MT5_PASSWORD,
        server=config.MT5_SERVER,
    )
    try:
        provider.connect()
    except ProviderError as e:
        print(f"[ผิดพลาด] {e}")
        return

    print("เชื่อมต่อสำเร็จ:", provider.terminal_info())
    print("เทียบค่า bid ด้านล่างกับราคา Bid บนกราฟ MT5 ของคุณ (กด Ctrl+C เพื่อหยุด)\n")

    try:
        while True:
            try:
                tick = provider.get_tick()
            except ProviderError as e:
                print(f"[ผิดพลาด] {e}")
                time.sleep(2)
                continue
            idle = provider.seconds_since_new_tick() or 0.0
            stale = "  <-- ราคานิ่ง (ตลาดปิด/การเชื่อมต่อมีปัญหา?)" if idle > config.STALE_AFTER_SECONDS else ""
            print(f"{time.strftime('%H:%M:%S')}  bid={tick.bid}  ask={tick.ask}  "
                  f"spread={tick.spread:.2f}  tick ใหม่ล่าสุดเมื่อ {idle:.0f} วิ ก่อน{stale}")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nหยุดแล้ว")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()
