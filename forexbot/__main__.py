"""Kullanim:
  python -m forexbot calistir             # demo hesapta botu baslat
  python -m forexbot veri-indir --adet 20000   # MT5'ten gecmis veriyi CSV'ye kaydet
  python -m forexbot backtest veri.csv    # gecmis veriyle test et
"""
from __future__ import annotations

import argparse
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="forexbot")
    p.add_argument("--ayarlar", default="ayarlar.json", help="ayar dosyasi (opsiyonel)")
    sub = p.add_subparsers(dest="komut", required=True)
    sub.add_parser("calistir", help="botu demo hesapta calistir")
    v = sub.add_parser("veri-indir", help="MT5'ten gecmis mumlari CSV'ye kaydet")
    v.add_argument("--adet", type=int, default=20000)
    v.add_argument("--cikti", default="veri.csv")
    bt = sub.add_parser("backtest", help="CSV verisiyle test")
    bt.add_argument("csv")
    bt.add_argument("--bakiye", type=float, default=10_000)
    bt.add_argument("--spread", type=float, default=0.00010, help="fiyat cinsinden (1 pip = 0.0001)")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler("bot.log", encoding="utf-8")],
    )
    from .config import Config
    cfg = Config.load(args.ayarlar)

    if args.komut == "backtest":
        from .backtest import load_csv, run_backtest
        res = run_backtest(load_csv(args.csv), cfg, args.bakiye, args.spread)
        print(res.summary())
        return 0

    from .mt5_broker import DemoOnlyError, MT5Broker
    try:
        broker = MT5Broker()
    except DemoOnlyError as e:
        logging.error("%s", e)
        return 2  # baslat.bat bunu gorunce yeniden denemez
    try:
        if args.komut == "veri-indir":
            df = broker.closed_bars(cfg.symbol, cfg.timeframe, args.adet)
            df.to_csv(args.cikti, index=False)
            print(f"{len(df)} mum kaydedildi: {args.cikti}")
        else:
            from .bot import Bot
            try:
                Bot(broker, cfg).run()
            except KeyboardInterrupt:
                logging.info("Ctrl+C: bot durduruldu (acik pozisyon SL/TP ile korunuyor).")
            except DemoOnlyError as e:
                logging.error("%s", e)
                return 2
    finally:
        broker.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
