"""Botun broker'dan bekledigi arayuz. Testlerde sahte broker kullanilir."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from .strategy import Side


@dataclass
class Position:
    ticket: int
    side: Side
    volume: float
    price_open: float
    profit: float = 0.0   # anlik kar/zarar (hesap para biriminde)


@dataclass
class SymbolSpec:
    tick_size: float
    tick_value: float
    vol_min: float
    vol_max: float
    vol_step: float
    digits: int


class Broker(Protocol):
    def closed_bars(self, symbol: str, timeframe: str, count: int) -> pd.DataFrame: ...
    def equity(self) -> float: ...
    def spec(self, symbol: str) -> SymbolSpec: ...
    def position(self, symbol: str, magic: int) -> Position | None: ...
    def open(self, symbol: str, side: Side, volume: float, sl: float, tp: float, magic: int) -> bool: ...
    def close(self, symbol: str, pos: Position, magic: int) -> bool: ...
