"""Tek islem: stratejinin son sinyali yonunde HEMEN bir islem acar (sadece demo).

Yon tahmin edilmez; stratejinin en son verdigi sinyalin yonu kullanilir.
Ana bottan ayri bir magic numarasiyla acilir, ona karismaz.
"""
from __future__ import annotations

import logging

from .broker import Broker
from .config import Config
from .risk import cap_by_margin, position_size
from .strategy import add_indicators, signal_at, stop_levels

log = logging.getLogger(__name__)

ONESHOT_MAGIC_OFFSET = 800
MAX_ONESHOT_RISK = 0.50


def open_one(broker: Broker, cfg: Config, risk: float) -> str:
    if not 0 < risk <= MAX_ONESHOT_RISK:
        raise ValueError(f"risk 0 ile {MAX_ONESHOT_RISK} arasinda olmali")
    magic = cfg.magic + ONESHOT_MAGIC_OFFSET
    if broker.position(cfg.symbol, magic):
        return "Bu komutla acilmis bir islem zaten acik; once onun kapanmasini bekle."
    bars = broker.closed_bars(cfg.symbol, cfg.timeframe, cfg.bars)
    ind = add_indicators(bars, cfg)
    side = next((s.side for i in range(len(ind) - 1, -1, -1)
                 if (s := signal_at(ind, i, cfg))), None)
    if side is None:
        return "Son mumlarda hic sinyal yok; islem acilmadi."
    atr, price = float(ind["atr"].iat[-1]), float(ind["close"].iat[-1])
    sl, tp = stop_levels(side, price, atr, cfg)
    spec = broker.spec(cfg.symbol)
    equity = broker.equity()
    volume = position_size(equity, risk, abs(price - sl), spec.tick_size, spec.tick_value,
                           spec.vol_min, spec.vol_max, spec.vol_step)
    capped = cap_by_margin(broker, cfg.symbol, side, volume, spec.vol_min, spec.vol_step)
    if capped < volume:
        log.warning("Lot %.2f -> %.2f (teminat siniri)", volume, capped)
        volume = capped
    if volume <= 0:
        return "Lot hesabi 0 cikti (bakiye bu risk icin yetersiz); islem acilmadi."
    risk_money = abs(price - sl) / spec.tick_size * spec.tick_value * volume
    log.warning("YUKSEK RISKLI TEK ISLEM: %s %s lot=%.2f SL=%.2f TP=%.2f (risk ~%.0f, bakiyenin %%%.0f'i)",
                side, cfg.symbol, volume, sl, tp, risk_money, 100 * risk_money / equity)
    if not broker.open(cfg.symbol, side, volume, sl, tp, magic):
        return ("Emir gonderilemedi ya da reddedildi. Piyasa kapali olabilir "
                "(altin her gece ~1 saat kapanir) ya da teminat yetersiz. Yukaridaki satirlara bak.")
    return (f"Acildi: {side} {cfg.symbol} {volume:.2f} lot. Stop-loss {sl:.2f}, hedef {tp:.2f}. "
            f"Stop'a takilirsa kayip ~{risk_money:,.0f} (bakiyenin %{100 * risk_money / equity:.0f}'i).")
