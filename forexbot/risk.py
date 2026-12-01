"""Pozisyon buyuklugu ve gunluk zarar korumasi."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date


def position_size(
    equity: float,
    risk_fraction: float,
    stop_distance: float,
    tick_size: float,
    tick_value: float,
    vol_min: float,
    vol_max: float,
    vol_step: float,
) -> float:
    """Stop'a takilirsa equity*risk_fraction kadar kaybettirecek lot.

    Minimum lot bile riski asiyorsa 0 doner (islem acilmaz).
    """
    if stop_distance <= 0 or tick_size <= 0 or tick_value <= 0:
        return 0.0
    loss_per_lot = stop_distance / tick_size * tick_value
    raw = equity * risk_fraction / loss_per_lot
    lots = math.floor(raw / vol_step + 1e-9) * vol_step
    lots = min(lots, vol_max)
    if lots < vol_min:
        return 0.0
    decimals = max(0, -int(math.floor(math.log10(vol_step))))
    return round(lots, decimals)


@dataclass
class DailyLossGuard:
    max_daily_loss: float
    _day: date | None = None
    _start_equity: float = 0.0
    tripped: bool = field(default=False)
    tripped_own: bool = field(default=False)   # bu botun kendi kaybiyla mi tetiklendi

    def check(self, today: date, equity: float) -> bool:
        """Islem yapmak serbestse True, gunluk limit asildiysa False."""
        if today != self._day:
            self._day = today
            self._start_equity = equity
            self.tripped = False
        if equity <= self._start_equity * (1 - self.max_daily_loss):
            self.tripped = True
        return not self.tripped

    def check_own(self, today: date, equity: float, own_pnl_today: float) -> bool:
        """Sadece bu botun bugunku kar/zararina bakar (diger botlarin kayiplari sayilmaz)."""
        if today != self._day:
            self._day = today
            self._start_equity = equity
            self.tripped = False
        if self.tripped and not self.tripped_own:
            self.tripped = False   # eski (hesap bazli) kontrolden kalan, baska botlarin kaybi
        if own_pnl_today <= -self.max_daily_loss * self._start_equity:
            self.tripped = self.tripped_own = True
        return not self.tripped

    def to_dict(self) -> dict:
        return {"day": self._day.isoformat() if self._day else None,
                "start_equity": self._start_equity, "tripped": self.tripped,
                "tripped_own": self.tripped_own}

    def restore(self, d: dict) -> None:
        self._day = date.fromisoformat(d["day"]) if d.get("day") else None
        self._start_equity = float(d.get("start_equity", 0.0))
        self.tripped = bool(d.get("tripped", False))
        self.tripped_own = bool(d.get("tripped_own", False))


def cap_by_margin(broker, symbol: str, side: str, volume: float, vol_min: float,
                  vol_step: float) -> float:
    """Lotu serbest teminatin yarisini asmayacak sekilde kirp (broker destekliyorsa)."""
    fn = getattr(broker, "max_volume", None)
    if fn is None:
        return volume
    cap = fn(symbol, side)
    if volume <= cap:
        return volume
    lots = math.floor(cap / vol_step + 1e-9) * vol_step
    decimals = max(0, -int(math.floor(math.log10(vol_step))))
    lots = round(lots, decimals)
    return lots if lots >= vol_min else 0.0
