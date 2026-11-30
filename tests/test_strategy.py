import numpy as np

from forexbot.config import Config
from forexbot.strategy import add_indicators, latest_signal, signal_at, stop_levels

CFG = Config()


def test_buy_signal_on_upward_cross(bars_factory):
    closes = np.r_[np.linspace(1.20, 1.10, 120), np.linspace(1.10, 1.16, 40)]
    bars = bars_factory(closes)
    ind = add_indicators(bars, CFG)
    sigs = [signal_at(ind, i, CFG) for i in range(len(ind))]
    sides = [s.side for s in sigs if s]
    assert sides == ["BUY"]


def test_sell_signal_on_downward_cross(bars_factory):
    closes = np.r_[np.linspace(1.10, 1.20, 120), np.linspace(1.20, 1.14, 40)]
    ind = add_indicators(bars_factory(closes), CFG)
    sides = [s.side for i in range(len(ind)) if (s := signal_at(ind, i, CFG))]
    assert sides == ["SELL"]


def test_no_signal_in_steady_trend(bars_factory):
    bars = bars_factory(np.linspace(1.10, 1.20, 200))
    assert latest_signal(bars, CFG) is None


def test_signal_does_not_use_future_bars(bars_factory):
    closes = np.r_[np.linspace(1.20, 1.10, 120), np.linspace(1.10, 1.16, 40)]
    full = add_indicators(bars_factory(closes), CFG)
    for i in range(CFG.ema_slow, len(closes)):
        partial = add_indicators(bars_factory(closes[: i + 1]), CFG)
        a, b = signal_at(full, i, CFG), signal_at(partial, i, CFG)
        assert (a is None) == (b is None)


def test_stop_levels():
    assert stop_levels("BUY", 1.1000, 0.0010, CFG) == (1.1000 - 0.0020, 1.1000 + 0.0030)
    sl, tp = stop_levels("SELL", 1.1000, 0.0010, CFG)
    assert sl > 1.1 > tp
