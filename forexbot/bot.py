"""Ana dongu: her yeni kapanan mumda bir kez karar verir."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from .broker import Broker
from .config import Config
from .risk import DailyLossGuard, position_size
from .strategy import latest_signal, stop_levels

log = logging.getLogger(__name__)


class Bot:
    def __init__(self, broker: Broker, cfg: Config) -> None:
        self.broker = broker
        self.cfg = cfg
        self.guard = DailyLossGuard(cfg.max_daily_loss)
        self.last_bar_time = None

    def stop_requested(self) -> bool:
        return Path(self.cfg.stop_file).exists()

    def step(self, now: datetime | None = None) -> str:
        """Bir kontrol turu. Ne yaptigini kisa bir metinle dondurur."""
        cfg, b = self.cfg, self.broker
        now = now or datetime.now(timezone.utc)

        if not self.guard.check(now.date(), b.equity()):
            pos = b.position(cfg.symbol, cfg.magic)
            if pos:
                log.warning("Gunluk zarar limiti! Pozisyon kapatiliyor.")
                b.close(cfg.symbol, pos, cfg.magic)
            return "gunluk-limit"

        bars = b.closed_bars(cfg.symbol, cfg.timeframe, cfg.bars)
        bar_time = bars["time"].iat[-1]
        if bar_time == self.last_bar_time:
            return "yeni-mum-yok"
        self.last_bar_time = bar_time

        sig = latest_signal(bars, cfg)
        if sig is None:
            return "sinyal-yok"

        pos = b.position(cfg.symbol, cfg.magic)
        if pos and pos.side == sig.side:
            return "zaten-acik"
        if pos:
            log.info("Ters sinyal (%s): mevcut %s pozisyon kapatiliyor", sig.side, pos.side)
            if not b.close(cfg.symbol, pos, cfg.magic):
                return "kapatma-hatasi"

        spec = b.spec(cfg.symbol)
        sl, tp = stop_levels(sig.side, sig.close, sig.atr, cfg)
        volume = position_size(
            b.equity(), cfg.risk_per_trade, abs(sig.close - sl),
            spec.tick_size, spec.tick_value, spec.vol_min, spec.vol_max, spec.vol_step,
        )
        if volume <= 0:
            log.warning("Lot hesabi 0 cikti (bakiye cok dusuk ya da stop cok genis), islem yok")
            return "lot-sifir"
        log.info("%s %s lot=%.2f SL=%.5f TP=%.5f", sig.side, cfg.symbol, volume, sl, tp)
        ok = b.open(cfg.symbol, sig.side, volume, sl, tp, cfg.magic)
        return f"acildi-{sig.side}" if ok else "acma-hatasi"

    def run(self) -> None:
        log.info("Bot basladi: %s %s. Durdurmak icin Ctrl+C ya da '%s' dosyasi olustur.",
                 self.cfg.symbol, self.cfg.timeframe, self.cfg.stop_file)
        while True:
            if self.stop_requested():
                log.warning("'%s' dosyasi bulundu, bot durduruluyor "
                            "(acik pozisyon SL/TP ile korunuyor).", self.cfg.stop_file)
                return
            try:
                result = self.step()
                if result not in ("yeni-mum-yok",):
                    log.info("Kontrol: %s", result)
            except Exception:  # baglanti kopmasi vb. botu oldurmesin
                log.exception("Hata, %s sn sonra tekrar denenecek", self.cfg.poll_seconds)
            time.sleep(self.cfg.poll_seconds)
