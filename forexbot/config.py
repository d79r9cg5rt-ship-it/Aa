"""Bot ayarlari. Varsayilanlar burada; istersen ayarlar.json ile degistir."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path


TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}


@dataclass
class Config:
    symbol: str = "EURUSD"
    strategy: str = "ema_cross"    # ema_cross, donchian, rsi2
    timeframe: str = "H1"          # M15, M30, H1, H4, D1
    ema_fast: int = 20
    ema_slow: int = 50
    atr_period: int = 14
    sl_atr: float = 2.0            # stop-loss = 2 x ATR
    tp_atr: float = 3.0            # take-profit = 3 x ATR
    risk_per_trade: float = 0.01   # islem basina bakiyenin %1'i
    max_daily_loss: float = 0.03   # gunluk %3 kayipta bot durur
    poll_seconds: int = 30
    magic: int = 202611            # botun emirlerini ayirt etmek icin
    stop_file: str = "STOP"        # bu dosya varsa bot durur
    state_file: str = "durum.json" # yeniden baslamada hatirlanacak durum
    bars: int = 300

    @classmethod
    def load(cls, path: str | Path | None) -> "Config":
        if not path or not Path(path).exists():
            return cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"Bilinmeyen ayar(lar): {', '.join(sorted(unknown))}")
        cfg = cls(**data)
        cfg.validate()
        return cfg

    def validate(self) -> None:
        from .strategy import STRATEGIES
        if self.strategy not in STRATEGIES:
            raise ValueError(f"strategy su degerlerden biri olmali: {', '.join(STRATEGIES)}")
        if self.timeframe not in TIMEFRAME_MINUTES:
            raise ValueError(f"timeframe su degerlerden biri olmali: {', '.join(TIMEFRAME_MINUTES)}")
        if self.ema_fast >= self.ema_slow:
            raise ValueError("ema_fast, ema_slow'dan kucuk olmali")
        if not 0 < self.risk_per_trade <= 0.02:
            raise ValueError("risk_per_trade 0 ile 0.02 (%2) arasinda olmali")
        if not 0 < self.max_daily_loss <= 0.10:
            raise ValueError("max_daily_loss 0 ile 0.10 (%10) arasinda olmali")
        if self.sl_atr <= 0 or self.tp_atr <= 0:
            raise ValueError("sl_atr ve tp_atr pozitif olmali")

    def to_dict(self) -> dict:
        return asdict(self)
