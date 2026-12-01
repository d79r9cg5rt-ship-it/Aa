"""Kripto piyasa tarayicisi: bircok borsanin herkese acik BTC fiyatini (ccxt) karsilastirir.

Islem YAPMAZ, hesap/API anahtari gerektirmez. Borsalar arasi fiyat farklarini olcer ve
piyasa_tarama.csv'ye kaydeder.
"""
from __future__ import annotations

import csv
import logging
import statistics
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

# (ccxt kimligi, denenecek semboller). TRY ciftleri ayni borsanin USDT/TRY kuruyla dolara cevrilir.
EXCHANGES = [
    ("binance", ["BTC/USDT"]), ("coinbase", ["BTC/USD", "BTC/USDT"]), ("kraken", ["BTC/USD"]),
    ("okx", ["BTC/USDT"]), ("bybit", ["BTC/USDT"]), ("bitstamp", ["BTC/USD"]),
    ("kucoin", ["BTC/USDT"]), ("gate", ["BTC/USDT"]), ("bitfinex", ["BTC/USD", "BTC/USDT"]),
    ("htx", ["BTC/USDT"]), ("mexc", ["BTC/USDT"]), ("bitget", ["BTC/USDT"]),
    ("btcturk", ["BTC/USDT", "BTC/TRY"]), ("paribu", ["BTC/TRY"]),
]
CSV_FILE = "piyasa_tarama.csv"


@dataclass
class Quote:
    exchange: str
    symbol: str
    bid: float
    ask: float

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread_pct(self) -> float:
        return (self.ask - self.bid) / self.mid * 100


def _to_usd(ex, symbol: str, bid: float, ask: float) -> tuple[float, float]:
    if not symbol.endswith("/TRY"):
        return bid, ask
    t = ex.fetch_ticker("USDT/TRY")
    rate = (t["bid"] + t["ask"]) / 2
    return bid / rate, ask / rate


def fetch_quotes(make_exchange: Callable[[str], object] | None = None,
                 exchanges=EXCHANGES) -> list[Quote]:
    if make_exchange is None:
        import ccxt  # type: ignore
        def make_exchange(eid):
            cls = getattr(ccxt, eid, None)
            return cls({"enableRateLimit": True, "timeout": 10000}) if cls else None
    quotes = []
    for eid, symbols in exchanges:
        ex = make_exchange(eid)
        if ex is None:
            log.info("%s: bu ccxt surumunde yok, atlaniyor", eid)
            continue
        for sym in symbols:
            try:
                t = ex.fetch_ticker(sym)
                if not t.get("bid") or not t.get("ask"):
                    continue
                bid, ask = _to_usd(ex, sym, float(t["bid"]), float(t["ask"]))
                quotes.append(Quote(eid, sym, bid, ask))
                break
            except Exception as e:
                log.info("%s %s okunamadi: %s", eid, sym, str(e)[:80])
    return quotes


def table(quotes: list[Quote]) -> str:
    if not quotes:
        return "Hicbir borsadan fiyat alinamadi (internet ya da ccxt sorunu)."
    med = statistics.median(q.mid for q in quotes)
    lines = [f"{'Borsa':<12}{'Sembol':<10}{'Fiyat ($)':>12}{'Spread':>9}{'Ortalamadan':>13}"]
    for q in sorted(quotes, key=lambda q: q.mid):
        dev = (q.mid - med) / med * 100
        lines.append(f"{q.exchange:<12}{q.symbol:<10}{q.mid:>12,.1f}{q.spread_pct:>8.3f}%{dev:>+12.3f}%")
    lo, hi = min(quotes, key=lambda q: q.ask), max(quotes, key=lambda q: q.bid)
    gap = (hi.bid - lo.ask) / lo.ask * 100
    lines += ["", f"Medyan: {med:,.1f} $   |   {len(quotes)} borsa",
              f"En ucuz alis: {lo.exchange} ({lo.ask:,.1f})  En pahali satis: {hi.exchange} ({hi.bid:,.1f})",
              f"Brut fark: {gap:+.3f}%  (islem ucretleri ~%0.1-0.2 x2, transfer suresi ve "
              f"ucreti dusulmeden; cogu zaman pratikte kazandirmaz)"]
    return "\n".join(lines)


def save(quotes: list[Quote], path: str = CSV_FILE, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    p = Path(path)
    new = not p.exists()
    with p.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["zaman", "borsa", "sembol", "alis", "satis"])
        for q in quotes:
            w.writerow([now.isoformat(timespec="seconds"), q.exchange, q.symbol,
                        round(q.bid, 2), round(q.ask, 2)])


def run(every_s: float = 60, loops: int | None = None, sleep=time.sleep, fetch=fetch_quotes) -> None:
    n = 0
    while loops is None or n < loops:
        n += 1
        qs = fetch()
        print(f"\n=== {datetime.now().strftime('%H:%M:%S')} ===")
        print(table(qs))
        save(qs)
        sleep(every_s)
