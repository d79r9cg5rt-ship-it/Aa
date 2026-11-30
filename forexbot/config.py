"""Bot ayarlari. Varsayilanlar burada; istersen ayarlar.json ile degistir."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields, replace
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
    # true yapilirsa (sadece demo) islem basina %50'ye, gunluk limit %100'e kadar izin verilir
    yuksek_risk: bool = False
    # Bos degilse bot bu listedeki her kombinasyonda ayni anda islem yapar.
    # Ornek: [{"symbol": "XAUUSD", "strategy": "donchian", "timeframe": "H4"}]
    portfolio: list = field(default_factory=list)

    def entries(self) -> list["Config"]:
        """Calistirilacak her (sembol, strateji, zaman) icin ayri bir Config."""
        if not self.portfolio:
            return [self]
        out = []
        for i, e in enumerate(self.portfolio):
            sym, strat, tf = e["symbol"].upper(), e["strategy"], e["timeframe"].upper()
            out.append(replace(
                self, symbol=sym, strategy=strat, timeframe=tf, portfolio=[],
                magic=self.magic + i + 1,
                state_file=f"durum_{sym}_{strat}_{tf}.json",
            ))
        return out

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
        seen = set()
        for e in self.portfolio:
            if not isinstance(e, dict) or set(e) != {"symbol", "strategy", "timeframe"}:
                raise ValueError('portfolio ogeleri {"symbol", "strategy", "timeframe"} olmali')
            if e["symbol"].upper() in seen:
                raise ValueError(f"portfolio'da ayni sembol iki kez var: {e['symbol']}")
            seen.add(e["symbol"].upper())
            replace(self, symbol=e["symbol"], strategy=e["strategy"],
                    timeframe=e["timeframe"].upper(), portfolio=[]).validate()
        if self.strategy not in STRATEGIES:
            raise ValueError(f"strategy su degerlerden biri olmali: {', '.join(STRATEGIES)}")
        if self.timeframe not in TIMEFRAME_MINUTES:
            raise ValueError(f"timeframe su degerlerden biri olmali: {', '.join(TIMEFRAME_MINUTES)}")
        if self.ema_fast >= self.ema_slow:
            raise ValueError("ema_fast, ema_slow'dan kucuk olmali")
        max_risk, max_daily = (0.50, 1.0) if self.yuksek_risk else (0.02, 0.10)
        if not 0 < self.risk_per_trade <= max_risk:
            raise ValueError(f"risk_per_trade 0 ile {max_risk} arasinda olmali"
                             + ("" if self.yuksek_risk else " (daha yuksegi icin yuksek_risk: true)"))
        if not 0 < self.max_daily_loss <= max_daily:
            raise ValueError(f"max_daily_loss 0 ile {max_daily} arasinda olmali")
        if self.sl_atr <= 0 or self.tp_atr <= 0:
            raise ValueError("sl_atr ve tp_atr pozitif olmali")

    def to_dict(self) -> dict:
        return asdict(self)
