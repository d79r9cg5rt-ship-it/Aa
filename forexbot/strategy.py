"""Stratejiler. Hepsi sadece KAPANMIS mumlara bakar (ileriye bakma yok).

Hangi stratejinin kullanilacagi ayarlar.json'daki "strategy" alaniyla secilir.
Parametreler testlerden ONCE sabitlendi; sonuca bakip ayarlanmadi.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Literal

import pandas as pd

from .config import Config

Side = Literal["BUY", "SELL"]


@dataclass
class Signal:
    side: Side
    atr: float
    close: float


@dataclass(frozen=True)
class StrategyDef:
    description: str
    prepare: Callable[[pd.DataFrame, Config], None]          # kolon ekler
    side: Callable[[pd.DataFrame, int], Side | None]         # i. mumda sinyal
    warmup: Callable[[Config], int]
    multipliers: Callable[[Config], tuple[float, float]]     # (SL x ATR, TP x ATR)


def _col(ind: pd.DataFrame, name: str, i: int) -> float:
    return float(ind[name].iat[i])


# --- 1) EMA kesisimi (trend takibi) ---
def _ema_prepare(df: pd.DataFrame, cfg: Config) -> None:
    df["ema_fast"] = df["close"].ewm(span=cfg.ema_fast, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=cfg.ema_slow, adjust=False).mean()


def _ema_side(ind: pd.DataFrame, i: int) -> Side | None:
    prev = _col(ind, "ema_fast", i - 1) - _col(ind, "ema_slow", i - 1)
    cur = _col(ind, "ema_fast", i) - _col(ind, "ema_slow", i)
    if prev <= 0 < cur:
        return "BUY"
    if prev >= 0 > cur:
        return "SELL"
    return None


# --- 2) Donchian kirilimi (trend takibi): 55 mumun zirvesi/dibi kirilinca ---
DONCHIAN_N = 55


def _don_prepare(df: pd.DataFrame, cfg: Config) -> None:
    df["don_hi"] = df["high"].rolling(DONCHIAN_N).max().shift(1)
    df["don_lo"] = df["low"].rolling(DONCHIAN_N).min().shift(1)


def _don_side(ind: pd.DataFrame, i: int) -> Side | None:
    c, pc = _col(ind, "close", i), _col(ind, "close", i - 1)
    hi, phi = _col(ind, "don_hi", i), _col(ind, "don_hi", i - 1)
    lo, plo = _col(ind, "don_lo", i), _col(ind, "don_lo", i - 1)
    if c > hi and not pc > phi:
        return "BUY"
    if c < lo and not pc < plo:
        return "SELL"
    return None


# --- 3) RSI(2) ortalamaya donus, EMA200 trend filtresiyle ---
def _rsi_prepare(df: pd.DataFrame, cfg: Config) -> None:
    delta = df["close"].diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    down = (-delta.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rs = up / down.replace(0, float("nan"))
    df["rsi2"] = (100 - 100 / (1 + rs)).fillna(100)
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()


def _rsi_side(ind: pd.DataFrame, i: int) -> Side | None:
    r, pr = _col(ind, "rsi2", i), _col(ind, "rsi2", i - 1)
    c, trend = _col(ind, "close", i), _col(ind, "ema200", i)
    if r < 10 <= pr and c > trend:
        return "BUY"
    if r > 90 >= pr and c < trend:
        return "SELL"
    return None


STRATEGIES: dict[str, StrategyDef] = {
    "ema_cross": StrategyDef(
        "EMA 20/50 kesisimi", _ema_prepare, _ema_side,
        lambda cfg: cfg.ema_slow, lambda cfg: (cfg.sl_atr, cfg.tp_atr)),
    "donchian": StrategyDef(
        "Donchian 55 kirilimi", _don_prepare, _don_side,
        lambda cfg: DONCHIAN_N + 1, lambda cfg: (2.0, 4.0)),
    "rsi2": StrategyDef(
        "RSI(2) ortalamaya donus + EMA200 filtresi", _rsi_prepare, _rsi_side,
        lambda cfg: 210, lambda cfg: (2.0, 1.5)),
}


def get(cfg: Config) -> StrategyDef:
    try:
        return STRATEGIES[cfg.strategy]
    except KeyError:
        raise ValueError(f"Bilinmeyen strateji: {cfg.strategy}. "
                         f"Secenekler: {', '.join(STRATEGIES)}") from None


def add_indicators(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    out = df.copy()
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
    get(cfg).prepare(out, cfg)
    return out


def signal_at(ind: pd.DataFrame, i: int, cfg: Config) -> Signal | None:
    """i. mum kapandiginda sinyal var mi? (ind: add_indicators ciktisi)"""
    s = get(cfg)
    if i < max(1, s.warmup(cfg)):
        return None
    atr = _col(ind, "atr", i)
    if not atr > 0:
        return None
    side = s.side(ind, i)
    return Signal(side, atr, _col(ind, "close", i)) if side else None


def latest_signal(closed_bars: pd.DataFrame, cfg: Config) -> Signal | None:
    ind = add_indicators(closed_bars, cfg)
    return signal_at(ind, len(ind) - 1, cfg)


def stop_levels(side: Side, entry: float, atr: float, cfg: Config) -> tuple[float, float]:
    sl_m, tp_m = get(cfg).multipliers(cfg)
    if side == "BUY":
        return entry - sl_m * atr, entry + tp_m * atr
    return entry + sl_m * atr, entry - tp_m * atr
