"""Gecmis veriyle test. Botla ayni strateji ve lot hesabini kullanir.

Varsayimlar (bilerek kotumser):
- Sinyal mum kapanisinda, giris bir sonraki mumun acilisinda.
- Ayni mumda hem SL hem TP degerse once SL'nin vurdugu kabul edilir.
- Her islemde spread maliyeti odenir.
- Kar/zarar kotasyon para biriminde (EURUSD icin USD) hesaplanir.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .config import Config
from .risk import position_size
from .strategy import add_indicators, signal_at, stop_levels

CONTRACT = 100_000  # 1 lot


@dataclass
class Trade:
    side: str
    entry_time: pd.Timestamp
    entry: float
    exit_time: pd.Timestamp
    exit: float
    lots: float
    pnl: float
    reason: str


@dataclass
class Result:
    start_equity: float
    end_equity: float
    trades: list[Trade] = field(default_factory=list)
    max_drawdown: float = 0.0

    def summary(self) -> str:
        n = len(self.trades)
        wins = [t for t in self.trades if t.pnl > 0]
        gross_win = sum(t.pnl for t in wins)
        gross_loss = -sum(t.pnl for t in self.trades if t.pnl <= 0)
        pf = gross_win / gross_loss if gross_loss else float("inf")
        ret = self.end_equity / self.start_equity - 1
        return "\n".join([
            f"Islem sayisi   : {n}",
            f"Kazanan oran   : {len(wins) / n:.1%}" if n else "Kazanan oran   : -",
            f"Baslangic      : {self.start_equity:,.2f}",
            f"Bitis          : {self.end_equity:,.2f}",
            f"Toplam getiri  : {ret:+.2%}",
            f"Kar faktoru    : {pf:.2f}  (1'in altinda = zarar eden strateji)",
            f"En buyuk dusus : {self.max_drawdown:.2%}",
        ])


@dataclass
class RawTrade:
    side: str
    entry_time: pd.Timestamp
    entry: float
    exit_time: pd.Timestamp
    exit: float
    stop_distance: float
    reason: str

    @property
    def r(self) -> float:
        """Kar/zarar, riske edilen mesafenin kati olarak (SL = -1R)."""
        direction = 1 if self.side == "BUY" else -1
        return (self.exit - self.entry) * direction / self.stop_distance


def simulate(bars: pd.DataFrame, cfg: Config, spread: float) -> list[RawTrade]:
    """Para biriminden bagimsiz islem simulasyonu (pozisyon buyuklugu yok)."""
    ind = add_indicators(bars.reset_index(drop=True), cfg)
    t, o, h, l = ind["time"], ind["open"].to_numpy(), ind["high"].to_numpy(), ind["low"].to_numpy()
    trades: list[RawTrade] = []
    pos = None

    def close_pos(i: int, price: float, reason: str) -> None:
        nonlocal pos
        trades.append(RawTrade(pos["side"], pos["time"], pos["entry"], t.iat[i], price,
                               pos["dist"], reason))
        pos = None

    for i in range(len(ind)):
        if pos:
            if pos["side"] == "BUY":
                if l[i] <= pos["sl"]:
                    close_pos(i, pos["sl"], "SL")
                elif h[i] >= pos["tp"]:
                    close_pos(i, pos["tp"], "TP")
            else:
                if h[i] >= pos["sl"]:
                    close_pos(i, pos["sl"], "SL")
                elif l[i] <= pos["tp"]:
                    close_pos(i, pos["tp"], "TP")

        sig = signal_at(ind, i, cfg)
        if sig is None or i + 1 >= len(ind):
            continue
        if pos and pos["side"] == sig.side:
            continue
        nxt = o[i + 1]
        if pos:
            close_pos(i + 1, nxt, "ters-sinyal")
        # spread: alista ask (yukari), satista bid (asagi) aleyhimize
        entry = nxt + spread if sig.side == "BUY" else nxt - spread
        sl, tp = stop_levels(sig.side, entry, sig.atr, cfg)
        pos = {"side": sig.side, "entry": entry, "sl": sl, "tp": tp,
               "dist": abs(entry - sl), "time": t.iat[i + 1]}

    if pos:
        close_pos(len(ind) - 1, float(ind["close"].iat[-1]), "test-sonu")
    return trades


def run_backtest(
    bars: pd.DataFrame,
    cfg: Config,
    start_equity: float = 10_000.0,
    spread: float = 0.00010,
    tick_size: float = 0.00001,
) -> Result:
    """Lot ve para hesabiyla backtest (kar/zarar kotasyon para biriminde)."""
    tick_value = tick_size * CONTRACT
    equity = peak = start_equity
    res = Result(start_equity, start_equity)
    for rt in simulate(bars, cfg, spread):
        lots = position_size(equity, cfg.risk_per_trade, rt.stop_distance,
                             tick_size, tick_value, 0.01, 100.0, 0.01)
        direction = 1 if rt.side == "BUY" else -1
        pnl = (rt.exit - rt.entry) * direction * lots * CONTRACT
        equity += pnl
        res.trades.append(Trade(rt.side, rt.entry_time, rt.entry, rt.exit_time,
                                rt.exit, lots, pnl, rt.reason))
        peak = max(peak, equity)
        res.max_drawdown = max(res.max_drawdown, 1 - equity / peak)
    res.end_equity = equity
    return res


def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    missing = {"time", "open", "high", "low", "close"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV'de eksik sutun(lar): {', '.join(sorted(missing))}")
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.sort_values("time").reset_index(drop=True)


def compare(frames: dict[str, pd.DataFrame], cfg: Config, start_equity: float = 10_000.0,
            spread: float = 0.00010) -> str:
    """Ayni stratejiyi farkli zaman dilimlerinde test edip tablo dondurur."""
    from dataclasses import replace

    rows = [f"{'Zaman':<6} {'Islem':>6} {'Kazanan':>8} {'Getiri':>9} {'KarFakt':>8} {'MaxDusus':>9}"]
    for tf, bars in frames.items():
        r = run_backtest(bars, replace(cfg, timeframe=tf), start_equity, spread)
        n = len(r.trades)
        wins = sum(t.pnl > 0 for t in r.trades)
        gw = sum(t.pnl for t in r.trades if t.pnl > 0)
        gl = -sum(t.pnl for t in r.trades if t.pnl <= 0)
        pf = gw / gl if gl else float("inf")
        ret = r.end_equity / r.start_equity - 1
        wr = f"{wins / n:.0%}" if n else "-"
        rows.append(f"{tf:<6} {n:>6} {wr:>8} {ret:>+9.1%} {pf:>8.2f} {r.max_drawdown:>9.1%}")
    rows.append("")
    rows.append("KarFakt 1'in altindaysa o zaman diliminde strateji zarar ettirmis demektir.")
    return "\n".join(rows)
