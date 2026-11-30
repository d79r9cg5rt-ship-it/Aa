import numpy as np

from forexbot.backtest import run_backtest
from forexbot.config import Config


def test_backtest_runs_and_accounts_consistently(bars_factory):
    rng = np.random.default_rng(0)
    closes = 1.10 + np.cumsum(rng.normal(0, 0.0015, 3000))
    res = run_backtest(bars_factory(closes), Config())
    assert len(res.trades) > 10
    assert abs(res.start_equity + sum(t.pnl for t in res.trades) - res.end_equity) < 1e-6
    assert 0 <= res.max_drawdown < 1
    assert "Islem sayisi" in res.summary()


def test_single_loss_is_about_one_percent(bars_factory):
    rng = np.random.default_rng(1)
    closes = 1.10 + np.cumsum(rng.normal(0, 0.0015, 3000))
    res = run_backtest(bars_factory(closes), Config(), spread=0.0)
    first_sl = next(t for t in res.trades if t.reason == "SL")
    assert -105 < first_sl.pnl < -80  # ~%1 of 10k (lot yuvarlamasi nedeniyle biraz az)


def test_compare_table_has_row_per_timeframe(bars_factory):
    from forexbot.backtest import compare
    rng = np.random.default_rng(2)
    frames = {tf: bars_factory(1.10 + np.cumsum(rng.normal(0, s, 2000)))
              for tf, s in [("M15", 0.0005), ("H1", 0.0012)]}
    table = compare(frames, Config())
    lines = table.splitlines()
    assert lines[1].startswith("M15") and lines[2].startswith("H1")
