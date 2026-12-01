"""Altin (XAUUSD) 1 dakikalik momentum kirilimi: 3-5 dakikalik kisa islemler.

Kurallar (testlerden ONCE sabitlendi):
- Trend: M1 kapanis > EMA50 ve EMA50 yukseliyor -> sadece AL; tersi -> sadece SAT
- Kirilim: kapanis son 15 mumun zirvesinin ustunde (dibinin altinda)
- Hareketlilik: ATR(14) son 240 mumun medyaninin ustunde
- Cikis: SL 1.5xATR, TP 2xATR, en gec 5 dakikada kapat
Sadece demo. Kisa vadede spread maliyeti buyuktur; once --backtest ile olc.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .broker import Broker
from .risk import cap_by_margin, position_size

log = logging.getLogger(__name__)

SCALP_MAGIC_OFFSET = 700


@dataclass(frozen=True)
class ScalpParams:
    lookback: int = 15
    ema: int = 50
    atr_n: int = 14
    vol_window: int = 240
    sl_atr: float = 1.5
    tp_atr: float = 2.0
    max_hold: int = 5          # dakika (M1 mum sayisi)


def indicators(bars: pd.DataFrame, p: ScalpParams = ScalpParams()) -> pd.DataFrame:
    df = bars.reset_index(drop=True).copy()
    prev = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - prev).abs(), (df["low"] - prev).abs()],
                   axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / p.atr_n, adjust=False).mean()
    df["ema"] = df["close"].ewm(span=p.ema, adjust=False).mean()
    df["hh"] = df["high"].rolling(p.lookback).max().shift(1)
    df["ll"] = df["low"].rolling(p.lookback).min().shift(1)
    df["atr_med"] = df["atr"].rolling(p.vol_window).median()
    up = (df["close"] > df["ema"]) & (df["ema"] > df["ema"].shift(1))
    down = (df["close"] < df["ema"]) & (df["ema"] < df["ema"].shift(1))
    active = df["atr"] > df["atr_med"]
    sig = np.where(up & active & (df["close"] > df["hh"]), 1,
                   np.where(down & active & (df["close"] < df["ll"]), -1, 0))
    sig[: max(p.vol_window, p.ema) + 1] = 0
    df["sig"] = sig
    return df


def backtest(bars: pd.DataFrame, spread: float, p: ScalpParams = ScalpParams()) -> list[float]:
    """Islem basina R (riske edilen mesafenin kati) listesi."""
    df = indicators(bars, p)
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    sig, atr = df["sig"].to_numpy(), df["atr"].to_numpy()
    rs, i, n = [], 0, len(df)
    while i < n - 1:
        if sig[i] == 0:
            i += 1
            continue
        d = int(sig[i])
        entry = o[i + 1] + d * spread
        dist = p.sl_atr * atr[i]
        sl, tp = entry - d * dist, entry + d * p.tp_atr * atr[i]
        exit_price, j = None, i + 1
        last = min(i + p.max_hold, n - 1)
        while j <= last:
            if (d == 1 and l[j] <= sl) or (d == -1 and h[j] >= sl):
                exit_price = sl
                break
            if (d == 1 and h[j] >= tp) or (d == -1 and l[j] <= tp):
                exit_price = tp
                break
            j += 1
        if exit_price is None:
            j = last
            exit_price = c[j]
        rs.append((exit_price - entry) * d / dist)
        i = j + 1
    return rs


@dataclass
class ScalpTrade:
    no: int
    side: str
    minutes: float
    profit: float


def run_live(
    broker: Broker,
    symbol: str,
    risk: float,
    magic: int,
    max_loss: float = 0.20,
    max_trades: int = 0,
    p: ScalpParams = ScalpParams(),
    poll_s: float = 5.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    trades_out: list[ScalpTrade] | None = None,
) -> list[ScalpTrade]:
    trades = trades_out if trades_out is not None else []
    spec = broker.spec(symbol)
    start_equity = broker.equity()
    if broker.position(symbol, magic):
        raise RuntimeError("Bu komutun acik bir islemi zaten var; once MT5'ten kapat.")
    last_bar = None
    opened_at = side_open = None
    last_profit = 0.0
    while not max_trades or len(trades) < max_trades:
        sleep(poll_s)
        pos = broker.position(symbol, magic)
        if opened_at is not None:
            held = (clock() - opened_at) / 60
            if pos is None:                          # SL/TP sunucuda calisti
                trades.append(ScalpTrade(len(trades) + 1, side_open, held, last_profit))
                log.info("Islem %d kapandi (SL/TP): %.2f", len(trades), last_profit)
                opened_at = None
            else:
                last_profit = pos.profit
                if held >= p.max_hold and broker.close(symbol, pos, magic):
                    trades.append(ScalpTrade(len(trades) + 1, side_open, held, pos.profit))
                    log.info("Islem %d kapandi (%d dk doldu): %.2f", len(trades), p.max_hold, pos.profit)
                    opened_at = None
            continue
        if broker.equity() <= start_equity * (1 - max_loss):
            log.warning("Kayip freni: bakiye %%%.0f dustu, durduruluyor.", max_loss * 100)
            break
        bars = broker.closed_bars(symbol, "M1", p.vol_window + p.ema + 20)
        t = bars["time"].iat[-1]
        if t == last_bar:
            continue
        last_bar = t
        df = indicators(bars, p)
        d = int(df["sig"].iat[-1])
        if d == 0:
            continue
        atr, price = float(df["atr"].iat[-1]), float(df["close"].iat[-1])
        side = "BUY" if d == 1 else "SELL"
        sl = price - d * p.sl_atr * atr
        tp = price + d * p.tp_atr * atr
        equity = broker.equity()
        vol = position_size(equity, risk, abs(price - sl), spec.tick_size, spec.tick_value,
                            spec.vol_min, spec.vol_max, spec.vol_step)
        capped = cap_by_margin(broker, symbol, side, vol, spec.vol_min, spec.vol_step)
        if capped < vol:
            log.warning("Lot %.2f -> %.2f (teminat siniri; gercek risk %%5'ten dusuk)", vol, capped)
            vol = capped
        if vol <= 0:
            log.warning("Lot 0 cikti, islem yok")
            continue
        log.info("Sinyal: %s %s lot=%.2f SL=%.2f TP=%.2f", side, symbol, vol, sl, tp)
        if broker.open(symbol, side, vol, sl, tp, magic):
            opened_at, side_open, last_profit = clock(), side, 0.0
    return trades


def summary(trades: list[ScalpTrade]) -> str:
    if not trades:
        return "Hic islem tamamlanmadi."
    total = sum(t.profit for t in trades)
    wins = sum(t.profit > 0 for t in trades)
    lines = [f"{'No':>3} {'Yon':<5} {'Dk':>4} {'Kar/Zarar':>11}"]
    lines += [f"{t.no:>3} {t.side:<5} {t.minutes:>4.1f} {t.profit:>11.2f}" for t in trades]
    lines.append(f"\n{len(trades)} islem, {wins} kazanc, toplam {total:+,.2f}")
    return "\n".join(lines)
