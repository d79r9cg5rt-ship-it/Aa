"""Ana dongu: her yeni kapanan mumda bir kez karar verir."""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .broker import Broker
from .config import Config
from .mt5_broker import DemoOnlyError
from .risk import DailyLossGuard, position_size
from .strategy import latest_signal, stop_levels

log = logging.getLogger(__name__)


class Bot:
    def __init__(self, broker: Broker, cfg: Config) -> None:
        self.broker = broker
        self.cfg = cfg
        self.guard = DailyLossGuard(cfg.max_daily_loss)
        self.last_bar_time = None
        self._load_state()

    # --- yeniden baslamada kaybolmamasi gereken durum ---
    def _load_state(self) -> None:
        path = Path(self.cfg.state_file)
        if not path.exists():
            return
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            self.guard.restore(d.get("guard", {}))
            if d.get("last_bar_time"):
                self.last_bar_time = pd.Timestamp(d["last_bar_time"])
            log.info("Onceki durum yuklendi: %s", d)
        except Exception:
            log.exception("Durum dosyasi okunamadi, sifirdan basliyor")

    def _save_state(self) -> None:
        d = {"guard": self.guard.to_dict(),
             "last_bar_time": self.last_bar_time.isoformat() if self.last_bar_time is not None else None}
        tmp = Path(self.cfg.state_file + ".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(self.cfg.state_file)

    def stop_requested(self) -> bool:
        return Path(self.cfg.stop_file).exists()

    def step(self, now: datetime | None = None) -> str:
        """Bir kontrol turu. Ne yaptigini kisa bir metinle dondurur."""
        try:
            return self._step(now or datetime.now(timezone.utc))
        finally:
            self._save_state()

    def _step(self, now: datetime) -> str:
        cfg, b = self.cfg, self.broker
        trading_allowed = getattr(b, "trading_allowed", None)
        if trading_allowed and not trading_allowed():
            return "algo-trading-kapali"

        pnl_since = getattr(b, "pnl_since", None)
        if pnl_since is not None:
            day_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
            ok = self.guard.check_own(now.date(), b.equity(),
                                      pnl_since(cfg.symbol, cfg.magic, day_start))
        else:
            ok = self.guard.check(now.date(), b.equity())
        if not ok:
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

    @property
    def name(self) -> str:
        return f"{self.cfg.symbol}/{self.cfg.strategy}/{self.cfg.timeframe}"

    def run(self) -> None:
        run_bots([self])


def run_bots(bots: list[Bot], max_loops: int | None = None) -> None:
    """Tum botlari ayni dongude calistirir. Ilk botun stop_file/poll ayari kullanilir."""
    first = bots[0].cfg
    log.info("Bot basladi: %s. Durdurmak icin Ctrl+C ya da '%s' dosyasi olustur.",
             ", ".join(b.name for b in bots), first.stop_file)
    warned = False
    loops = 0
    while max_loops is None or loops < max_loops:
        loops += 1
        if bots[0].stop_requested():
            log.warning("'%s' dosyasi bulundu, bot durduruluyor "
                        "(acik pozisyonlar SL/TP ile korunuyor).", first.stop_file)
            return
        for bot in bots:
            try:
                result = bot.step()
                if result == "algo-trading-kapali":
                    if not warned:
                        log.warning("MT5'te 'Algo Trading' kapali! Ust menuden ac. Islem yapilmiyor.")
                        warned = True
                    break
                if result != "yeni-mum-yok":
                    warned = False
                    log.info("%s: %s", bot.name, result)
            except DemoOnlyError:
                raise
            except Exception:  # baglanti kopmasi vb. botu oldurmesin
                log.exception("%s: hata, %s sn sonra tekrar denenecek", bot.name, first.poll_seconds)
                reconnect = getattr(bot.broker, "reconnect", None)
                if reconnect:
                    try:
                        reconnect()
                    except Exception:
                        log.exception("Yeniden baglanma basarisiz")
                break
        time.sleep(first.poll_seconds)
