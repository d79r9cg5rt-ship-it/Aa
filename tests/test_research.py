from dataclasses import replace

import numpy as np
import pytest

from forexbot.backtest import RawTrade, simulate
from forexbot.config import Config
from forexbot.research import Stats, evaluate, format_table
from forexbot.strategy import STRATEGIES, add_indicators, signal_at, stop_levels


def random_walk(bars_factory, n=3000, seed=0, vol=0.0012):
    rng = np.random.default_rng(seed)
    return bars_factory(1.10 + np.cumsum(rng.normal(0, vol, n)))


@pytest.mark.parametrize("name", list(STRATEGIES))
def test_every_strategy_trades_and_never_looks_ahead(bars_factory, name):
    cfg = Config(strategy=name)
    bars = random_walk(bars_factory, 1500, seed=4)
    full = add_indicators(bars, cfg)
    sigs = [signal_at(full, i, cfg) for i in range(len(full))]
    assert sum(s is not None for s in sigs) > 3
    for i in range(300, len(bars), 97):
        part = add_indicators(bars.iloc[: i + 1], cfg)
        a, b = sigs[i], signal_at(part, i, cfg)
        assert (a is None and b is None) or (a.side == b.side)


@pytest.mark.parametrize("name", list(STRATEGIES))
def test_stop_levels_on_correct_side(name):
    cfg = Config(strategy=name)
    sl, tp = stop_levels("BUY", 1.1, 0.001, cfg)
    assert sl < 1.1 < tp
    sl, tp = stop_levels("SELL", 1.1, 0.001, cfg)
    assert tp < 1.1 < sl


def test_r_multiple():
    t = RawTrade("BUY", None, 1.1000, None, 1.0980, 0.0020, "SL")
    assert t.r == pytest.approx(-1.0)
    t = RawTrade("SELL", None, 1.1000, None, 1.0970, 0.0020, "TP")
    assert t.r == pytest.approx(1.5)


def test_sl_trades_lose_exactly_one_r(bars_factory):
    trades = simulate(random_walk(bars_factory), Config(strategy="donchian"), 0.0)
    sl = [t for t in trades if t.reason == "SL"]
    assert sl and all(t.r == pytest.approx(-1.0) for t in sl)


def test_stats():
    s = Stats.from_r([1, -1, 2, -1])
    assert s.trades == 4 and s.win_rate == 0.5 and s.pf == pytest.approx(1.5)
    assert s.max_dd > 0
    assert Stats.from_r([]).trades == 0


def test_evaluate_splits_and_formats(bars_factory):
    rows = evaluate(random_walk(bars_factory, 4000), Config(timeframe="H1"), "EURUSD", 0.0001)
    assert len(rows) == len(STRATEGIES)
    for r in rows:
        assert r.dev.trades > 0 and r.oos.trades > 0
    table = format_table(rows)
    assert "gorulmemis" in table and "kombinasyon gecti" in table


def test_unknown_strategy_rejected(tmp_path):
    p = tmp_path / "a.json"
    p.write_text('{"strategy": "sihirli"}')
    with pytest.raises(ValueError):
        Config.load(p)
