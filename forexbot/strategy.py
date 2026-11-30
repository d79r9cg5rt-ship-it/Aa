"""EMA kesisim stratejisi. Sadece KAPANMIS mumlara bakar (ileriye bakma yok)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from .config import Config

Side = Literal["BUY", "SELL"]


@dataclass
class Signal:
    side: Side
    atr: float
    close: float


def add_indicators(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    out = df.copy()
    out["ema_fast"] = out["close"].ewm(span=cfg.ema_fast, adjust=False).mean()
    out["ema_slow"] = out["close"].ewm(span=cfg.ema_slow, adjust=False).mean()
    prev_close = out["close"].shift(1)
    tr = pd.concat(
        [
            out["high"] - out["low"],
            (out["high"] - prev_close).abs(),
            (out["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr"] = tr.ewm(alpha=1 / cfg.atr_period, adjust=False).mean()
    return out


def signal_at(ind: pd.DataFrame, i: int, cfg: Config) -> Signal | None:
    """i. mum kapandiginda sinyal var mi? (ind: add_indicators ciktisi)"""
    if i < cfg.ema_slow or i < 1:
        return None
    prev_diff = ind["ema_fast"].iat[i - 1] - ind["ema_slow"].iat[i - 1]
    diff = ind["ema_fast"].iat[i] - ind["ema_slow"].iat[i]
    atr = float(ind["atr"].iat[i])
    close = float(ind["close"].iat[i])
    if atr <= 0:
        return None
    if prev_diff <= 0 < diff:
        return Signal("BUY", atr, close)
    if prev_diff >= 0 > diff:
        return Signal("SELL", atr, close)
    return None


def latest_signal(closed_bars: pd.DataFrame, cfg: Config) -> Signal | None:
    ind = add_indicators(closed_bars, cfg)
    return signal_at(ind, len(ind) - 1, cfg)


def stop_levels(side: Side, entry: float, atr: float, cfg: Config) -> tuple[float, float]:
    if side == "BUY":
        return entry - cfg.sl_atr * atr, entry + cfg.tp_atr * atr
    return entry + cfg.sl_atr * atr, entry - cfg.tp_atr * atr
