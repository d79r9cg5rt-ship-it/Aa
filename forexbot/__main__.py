"""Kullanim:
  python -m forexbot calistir             # demo hesapta botu baslat
  python -m forexbot veri-indir --adet 20000   # MT5'ten gecmis veriyi CSV'ye kaydet
  python -m forexbot backtest veri.csv    # gecmis veriyle test et
  python -m forexbot karsilastir          # M5..H4 zaman dilimlerini karsilastir
  python -m forexbot arastir              # 3 strateji x 5 sembol x H1/H4, gorulmemis veri testi
  python -m forexbot --zaman M15 calistir # ayarlardaki zaman dilimini ezer
"""
from __future__ import annotations

import argparse
import logging
import sys


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="forexbot")
    p.add_argument("--ayarlar", default="ayarlar.json", help="ayar dosyasi (opsiyonel)")
    p.add_argument("--zaman", help="zaman dilimi: M1, M5, M15, M30, H1, H4, D1")
    sub = p.add_subparsers(dest="komut", required=True)
    sub.add_parser("calistir", help="botu demo hesapta calistir")
    v = sub.add_parser("veri-indir", help="MT5'ten gecmis mumlari CSV'ye kaydet")
    v.add_argument("--adet", type=int, default=20000)
    v.add_argument("--cikti", default="veri.csv")
    bt = sub.add_parser("backtest", help="CSV verisiyle test")
    bt.add_argument("csv")
    bt.add_argument("--bakiye", type=float, default=10_000)
    bt.add_argument("--spread", type=float, default=0.00010, help="fiyat cinsinden (1 pip = 0.0001)")
    k = sub.add_parser("karsilastir", help="farkli zaman dilimlerini backtest ile karsilastir")
    k.add_argument("--gun", type=int, default=365, help="kac gunluk veri (varsayilan 365)")
    k.add_argument("--zamanlar", default="M5,M15,M30,H1,H4")
    k.add_argument("--bakiye", type=float, default=10_000)
    k.add_argument("--spread", type=float, default=None,
                   help="fiyat cinsinden; verilmezse broker'in guncel spread'i kullanilir")
    a = sub.add_parser("arastir", help="stratejileri farkli sembollerde dürüstce test et")
    a.add_argument("--yil", type=float, default=3, help="kac yillik veri (varsayilan 3)")
    a.add_argument("--zamanlar", default="H1,H4")
    a.add_argument("--semboller", default="EURUSD,GBPUSD,USDJPY,AUDUSD,XAUUSD")
    a.add_argument("--uygula", action="store_true",
                   help="testi gecen kombinasyonlari ayarlar.json'a portfoy olarak yaz")
    h = sub.add_parser("hizli-test", help="kucuk lotla art arda islem acip kara gecince kapat (demo)")
    h.add_argument("--adet", type=int, default=10, help="0 = durmadan devam et")
    h.add_argument("--max-kayip", type=float, default=0.05, help="bu kadar kayipta dur (0.05 = %%5)")
    h.add_argument("--sembol", default="EURUSD")
    h.add_argument("--zaman-asimi", type=int, default=600, help="saniye; kara gecmezse kapat")
    o = sub.add_parser("islem-ac", help="stratejinin son sinyali yonunde hemen tek islem ac (demo)")
    o.add_argument("--risk", type=float, default=0.30, help="bakiyenin kesri, orn 0.30 = %%30")
    sc = sub.add_parser("scalp", help="altin 1 dk momentum kirilimi, 3-5 dk islemler (demo)")
    sc.add_argument("--backtest", action="store_true", help="canli islem yerine gecmis veriyle olc")
    sc.add_argument("--gun", type=int, default=30, help="backtest icin kac gunluk M1 verisi")
    sc.add_argument("--risk", type=float, default=0.05, help="islem basina risk (0.05 = %%5)")
    sc.add_argument("--max-kayip", type=float, default=0.20, help="bu kadar toplam kayipta dur")
    sc.add_argument("--sembol", default="XAUUSD")
    sc.add_argument("--spread", type=float, default=0.30, help="backtest spread'i (fiyat cinsinden)")
    rp = sub.add_parser("rapor", help="bot bazinda islem raporu")
    rp.add_argument("--gun", type=int, default=7, help="son kac gun (varsayilan 7)")
    hb = sub.add_parser("haber", help="kripto haberlerini anlik oku; gozlem ya da islem modu")
    hb.add_argument("--islem", action="store_true", help="islem modu (varsayilan: sadece gozlem)")
    hb.add_argument("--risk", type=float, default=0.01)
    hb.add_argument("--varliklar", default="kripto,altin,euro", help="kripto, altin, euro")
    pt = sub.add_parser("piyasa-tara", help="bircok kripto borsasinin BTC fiyatini karsilastir")
    pt.add_argument("--sure", type=int, default=60, help="kac saniyede bir tara")
    sub.add_parser("haber-rapor", help="gozlem kayitlarindan haber etkisini olc")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler("bot.log", encoding="utf-8")],
    )
    from .config import Config
    cfg = Config.load(args.ayarlar)
    if args.zaman:
        cfg.timeframe = args.zaman.upper()
        cfg.validate()

    if args.komut == "piyasa-tara":
        from . import scanner
        try:
            scanner.run(args.sure)
        except KeyboardInterrupt:
            print("\nDurduruldu.")
        return 0

    if args.komut == "haber-rapor":
        from .news import report
        print(report())
        return 0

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
        if args.komut == "haber":
            from . import news
            if not 0 < args.risk <= 0.30:
                raise SystemExit("--risk 0 ile 0.30 arasinda olmali")
            bots = []
            for key in [k.strip().lower() for k in args.varliklar.split(",")]:
                if key not in news.PROFILES:
                    raise SystemExit(f"Bilinmeyen varlik: {key} (kripto, altin, euro)")
                prof = news.PROFILES[key]
                try:
                    broker.price(prof.symbol)
                except Exception as e:
                    print(f"{prof.symbol} atlaniyor: {e}")
                    continue
                bots.append(news.NewsBot(broker, prof.symbol, cfg.magic + prof.magic_offset,
                                         trade=args.islem, risk=args.risk,
                                         threshold=prof.threshold, profile=prof,
                                         seen_path=f"haber_gorulen_{key}.json"))
            if not bots:
                raise SystemExit("Hicbir enstruman icin fiyat alinamadi.")
            try:
                news.run(bots)
            except KeyboardInterrupt:
                print("\nDurduruldu.")
        elif args.komut == "rapor":
            from datetime import datetime, timedelta, timezone
            from .report import build_report
            since = datetime.now(timezone.utc) - timedelta(days=args.gun)
            print(f"Son {args.gun} gun, bot bazinda:\n")
            print(build_report(broker.deals(since), cfg))
        elif args.komut == "scalp":
            from . import scalper
            from .research import Stats
            sym = args.sembol.upper()
            if not 0 < args.risk <= 0.30:
                raise SystemExit("--risk 0 ile 0.30 arasinda olmali")
            if args.backtest:
                bars = broker.closed_bars(sym, "M1", int(args.gun * 1440 * 5 / 7))
                days = (bars["time"].iat[-1] - bars["time"].iat[0]).days
                rs = scalper.backtest(bars, args.spread)
                st = Stats.from_r(rs, args.risk)
                half = len(rs) // 2
                a, b = Stats.from_r(rs[:half], args.risk), Stats.from_r(rs[half:], args.risk)
                print(f"{sym} M1, ~{days} gun, spread={args.spread}, islem basina risk %{args.risk*100:.0f}")
                print(f"Islem: {st.trades}  Kazanan: {st.win_rate:.0%}  Kar faktoru: {st.pf:.2f}")
                print(f"Toplam getiri: {st.ret:+.1%}  En buyuk dusus: {st.max_dd:.1%}")
                print(f"Ilk yari KF {a.pf:.2f} ({a.ret:+.1%}) | Ikinci yari KF {b.pf:.2f} ({b.ret:+.1%})")
                print("Kar faktoru 1'in altindaysa strateji maliyetler dahil zarar ettirmis demektir.")
            else:
                trades = []
                try:
                    scalper.run_live(broker, sym, args.risk, cfg.magic + scalper.SCALP_MAGIC_OFFSET,
                                     max_loss=args.max_kayip, trades_out=trades)
                except KeyboardInterrupt:
                    print("\nCtrl+C: durduruldu. (Acik islem varsa SL/TP ile korunuyor.)")
                print(scalper.summary(trades))
        elif args.komut == "islem-ac":
            from .oneshot import open_one
            print(open_one(broker, cfg.entries()[0], args.risk))
        elif args.komut == "hizli-test":
            from .quicktest import TEST_MAGIC_OFFSET, run_quick_test, summary
            res = []
            try:
                res = run_quick_test(broker, args.sembol.upper(), args.adet,
                                     cfg.magic + TEST_MAGIC_OFFSET, args.zaman_asimi,
                                     max_loss=args.max_kayip, results_out=res)
            except KeyboardInterrupt:
                print("\nCtrl+C: durduruldu. (Acik test islemi varsa SL/TP ile korunuyor.)")
            print()
            print(summary(res))
        elif args.komut == "arastir":
            from dataclasses import replace
            from .config import TIMEFRAME_MINUTES
            from .research import TYPICAL_SPREAD, evaluate, format_table
            rows = []
            for tf in [t.strip().upper() for t in args.zamanlar.split(",")]:
                if tf not in TIMEFRAME_MINUTES:
                    raise SystemExit(f"Gecersiz zaman dilimi: {tf}")
                count = int(args.yil * 365 * 5 / 7 * 24 * 60 / TIMEFRAME_MINUTES[tf])
                for sym in [x.strip().upper() for x in args.semboller.split(",")]:
                    try:
                        bars = broker.closed_bars(sym, tf, count)
                    except Exception as e:
                        print(f"{sym} {tf}: veri alinamadi, atlaniyor ({e})")
                        continue
                    spread = TYPICAL_SPREAD.get(sym) or broker.current_spread(sym)
                    days = (bars["time"].iat[-1] - bars["time"].iat[0]).days
                    print(f"{sym} {tf}: {len(bars)} mum (~{days} gun), spread={spread}")
                    rows += evaluate(bars, replace(cfg, symbol=sym, timeframe=tf), sym, spread)
            print()
            print(format_table(rows))
            if args.uygula:
                from .research import apply_portfolio
                print()
                print(apply_portfolio(rows, args.ayarlar))
        elif args.komut == "karsilastir":
            from .backtest import compare
            from .config import TIMEFRAME_MINUTES
            tfs = [t.strip().upper() for t in args.zamanlar.split(",")]
            frames = {}
            for tf in tfs:
                if tf not in TIMEFRAME_MINUTES:
                    raise SystemExit(f"Gecersiz zaman dilimi: {tf}")
                # haftada ~5 islem gunu
                count = int(args.gun * 5 / 7 * 24 * 60 / TIMEFRAME_MINUTES[tf]) + cfg.ema_slow * 3
                frames[tf] = broker.closed_bars(cfg.symbol, tf, count)
                print(f"{tf}: {len(frames[tf])} mum indirildi")
            spread = args.spread if args.spread is not None else broker.current_spread(cfg.symbol)
            print(f"\n{cfg.symbol}, son {args.gun} gun, spread={spread:.5f}\n")
            print(compare(frames, cfg, args.bakiye, spread))
        elif args.komut == "veri-indir":
            df = broker.closed_bars(cfg.symbol, cfg.timeframe, args.adet)
            df.to_csv(args.cikti, index=False)
            print(f"{len(df)} mum kaydedildi: {args.cikti}")
        else:
            from .bot import Bot, run_bots
            try:
                run_bots([Bot(broker, c) for c in cfg.entries()])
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
