import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))

import numpy as np
import pandas as pd
import pytest

from forexbot import scalper
from forexbot.broker import Position, SymbolSpec
from test_quicktest import Clock


def gold_bars(n=3000, seed=0, drift=0.0):
    rng = np.random.default_rng(seed)
    close = 3600 + np.cumsum(rng.normal(drift, 1.0, n))
    open_ = np.r_[close[0], close[:-1]]
    return pd.DataFrame({
        "time": pd.date_range("2026-11-01", periods=n, freq="min", tz="UTC"),
        "open": open_, "high": np.maximum(open_, close) + 0.3,
        "low": np.minimum(open_, close) - 0.3, "close": close})


def test_signals_exist_and_no_lookahead():
    bars = gold_bars()
    full = scalper.indicators(bars)
    assert (full["sig"] != 0).sum() > 10
    for i in range(400, 3000, 211):
        part = scalper.indicators(bars.iloc[: i + 1])
        assert part["sig"].iat[-1] == full["sig"].iat[i]


def test_backtest_r_bounds_and_cost():
    bars = gold_bars()
    rs = scalper.backtest(bars, 0.0)
    assert rs and all(-1.0 - 1e-9 <= r <= 2 / 1.5 + 1e-9 for r in rs)
    costly = scalper.backtest(bars, 0.5)
    assert np.mean(costly) < np.mean(rs)


class LiveBroker:
    def __init__(self, bars):
        self.bars, self.pos, self.opened, self.closed = bars, None, [], 0
        self.calls = 0

    def spec(self, s):
        return SymbolSpec(0.01, 1.0, 0.01, 100, 0.01, 2)

    def equity(self):
        return 100_000.0

    def closed_bars(self, s, tf, n):
        assert tf == "M1"
        self.calls += 1
        k = 1000 + self.calls       # her cagrida yeni bir mum kapanmis gibi
        return self.bars.iloc[:k]

    def position(self, s, m):
        return self.pos

    def open(self, s, side, vol, sl, tp, m):
        self.opened.append((side, vol, sl, tp))
        self.pos = Position(1, side, vol, 0.0, profit=12.5)
        return True

    def close(self, s, pos, m):
        self.closed += 1
        self.pos = None
        return True


def test_live_opens_and_closes_after_max_hold():
    b = LiveBroker(gold_bars())
    c = Clock()
    trades = scalper.run_live(b, "XAUUSD", 0.05, 1, max_trades=2, poll_s=60,
                              sleep=c.sleep, clock=c)
    assert len(trades) == 2 and b.closed == 2
    side, vol, sl, tp = b.opened[0]
    assert vol > 0 and ((sl < tp) if side == "BUY" else (sl > tp))
    assert all(t.minutes >= 5 for t in trades)
    assert "2 islem" in scalper.summary(trades)
