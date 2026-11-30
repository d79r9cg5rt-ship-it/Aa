"""Hizli test: kucuk lotla art arda islem ac, kara gecince (ya da zaman asiminda) kapat.

AMAC: botun gercek MT5'te emir acip kapatabildigini gostermek.
Bu bir kazanc stratejisi DEGILDIR; spread yuzunden uzun vadede zarar ettirmesi beklenir.
Ana bottan ayri bir magic numarasiyla calisir, ona karismaz.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable

from .broker import Broker

log = logging.getLogger(__name__)

TEST_MAGIC_OFFSET = 900


@dataclass
class QuickResult:
    no: int
    side: str
    seconds: float
    profit: float
    reason: str


def _atr(bars, n: int = 14) -> float:
    prev = bars["close"].shift(1)
    tr = (bars["high"] - bars["low"]).combine((bars["high"] - prev).abs(), max).combine(
        (bars["low"] - prev).abs(), max)
    return float(tr.tail(n).mean())


def run_quick_test(
    broker: Broker,
    symbol: str,
    count: int,
    magic: int,
    timeout_s: float = 600,
    poll_s: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    max_loss: float = 0.05,
    retry_s: float = 60,
    results_out: list[QuickResult] | None = None,
) -> list[QuickResult]:
    """count=0: durmadan devam eder (Ctrl+C ya da kayip freni ile durur)."""
    spec = broker.spec(symbol)
    results: list[QuickResult] = results_out if results_out is not None else []
    if broker.position(symbol, magic):
        raise RuntimeError("Onceki testten acik pozisyon var; once MT5'ten kapat.")
    start_equity = broker.equity()
    failures = 0
    while count == 0 or len(results) < count:
        if broker.equity() <= start_equity * (1 - max_loss):
            log.warning("Kayip freni: bakiye baslangica gore %%%.0f dustu, durduruluyor.", max_loss * 100)
            break
        bars = broker.closed_bars(symbol, "M1", 50)
        last = bars.iloc[-1]
        side = "BUY" if last["close"] >= last["open"] else "SELL"
        dist = 5 * _atr(bars)  # koruma stop'u; normalde kara gecince kapanir
        price = float(last["close"])
        sl, tp = (price - dist, price + 3 * dist) if side == "BUY" else (price + dist, price - 3 * dist)
        no = len(results) + 1
        log.info("Islem %d%s: %s %s %.2f lot aciliyor", no, f"/{count}" if count else "",
                 side, symbol, spec.vol_min)
        if not broker.open(symbol, side, spec.vol_min, sl, tp, magic):
            failures += 1
            if count and failures >= 3:
                log.error("Emir 3 kez acilamadi, test durduruldu.")
                break
            log.warning("Emir acilamadi, %.0f sn sonra tekrar denenecek.", retry_s)
            sleep(retry_s)
            continue
        failures = 0
        start, last_profit = clock(), 0.0
        while True:
            sleep(poll_s)
            pos = broker.position(symbol, magic)
            elapsed = clock() - start
            if pos is None:
                results.append(QuickResult(no, side, elapsed, last_profit, "SL/TP"))
                break
            last_profit = pos.profit
            if pos.profit > 0 or elapsed >= timeout_s:
                reason = "kar" if pos.profit > 0 else "zaman-asimi"
                if broker.close(symbol, pos, magic):
                    results.append(QuickResult(no, side, elapsed, pos.profit, reason))
                    break
                log.error("Kapatma basarisiz, tekrar denenecek")
        r = results[-1]
        log.info("Test %d kapandi: %s, %.2f, %.0f sn", r.no, r.reason, r.profit, r.seconds)
    return results


def summary(results: list[QuickResult]) -> str:
    if not results:
        return "Hic islem tamamlanmadi."
    lines = [f"{'No':>3} {'Yon':<5} {'Sure(sn)':>9} {'Kar/Zarar':>10}  Neden"]
    for r in results:
        lines.append(f"{r.no:>3} {r.side:<5} {r.seconds:>9.0f} {r.profit:>10.2f}  {r.reason}")
    total = sum(r.profit for r in results)
    wins = sum(r.profit > 0 for r in results)
    lines += ["", f"{len(results)} islem, {wins} kazanc, toplam: {total:+.2f}",
              "Not: Kazanma orani yuksek gorunse de kayiplar kazanclardan buyuk olabilir;",
              "bu yontem uzun vadede kazanc stratejisi degildir."]
    return "\n".join(lines)
