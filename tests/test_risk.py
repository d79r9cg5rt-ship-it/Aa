from datetime import date

import pytest

from forexbot.config import Config
from forexbot.risk import DailyLossGuard, position_size


def test_position_size_risks_one_percent():
    # 10k bakiye, %1 = 100$, stop 20 pip = 0.0020, EURUSD lot basi pip 10$
    lots = position_size(10_000, 0.01, 0.0020, 0.00001, 1.0, 0.01, 100, 0.01)
    assert lots == 0.5


def test_position_size_rounds_down_and_respects_min():
    assert position_size(10_000, 0.01, 0.0030, 0.00001, 1.0, 0.01, 100, 0.01) == 0.33
    assert position_size(50, 0.01, 0.0100, 0.00001, 1.0, 0.01, 100, 0.01) == 0.0


def test_position_size_caps_at_max():
    assert position_size(1e9, 0.01, 0.0010, 0.00001, 1.0, 0.01, 5, 0.01) == 5


def test_daily_guard_trips_and_resets():
    g = DailyLossGuard(0.03)
    d1, d2 = date(2026, 1, 1), date(2026, 1, 2)
    assert g.check(d1, 10_000)
    assert g.check(d1, 9_750)
    assert not g.check(d1, 9_700)
    assert not g.check(d1, 10_000)  # ayni gun geri donse bile kapali kalir
    assert g.check(d2, 9_700)       # yeni gun, yeni baslangic


def test_config_rejects_dangerous_values(tmp_path):
    p = tmp_path / "a.json"
    p.write_text('{"risk_per_trade": 0.2}')
    with pytest.raises(ValueError):
        Config.load(p)
    p.write_text('{"riks": 0.01}')
    with pytest.raises(ValueError):
        Config.load(p)


def test_config_rejects_unknown_timeframe(tmp_path):
    p = tmp_path / "a.json"
    p.write_text('{"timeframe": "H2"}')
    with pytest.raises(ValueError):
        Config.load(p)
    p.write_text('{"timeframe": "M15"}')
    assert Config.load(p).timeframe == "M15"


def test_cli_timeframe_override_is_validated(tmp_path, bars_factory):
    import numpy as np
    from forexbot.__main__ import main
    rng = np.random.default_rng(3)
    csv = tmp_path / "v.csv"
    bars_factory(1.1 + np.cumsum(rng.normal(0, 0.001, 500))).to_csv(csv, index=False)
    assert main(["--zaman", "m15", "backtest", str(csv)]) == 0
    with pytest.raises(ValueError):
        main(["--zaman", "H2", "backtest", str(csv)])


def test_cap_by_margin():
    from types import SimpleNamespace as NS
    from forexbot.risk import cap_by_margin
    b = NS(max_volume=lambda sym, side: 3.456)
    assert cap_by_margin(b, "XAUUSD", "BUY", 20.0, 0.01, 0.01) == 3.45
    assert cap_by_margin(b, "XAUUSD", "BUY", 1.0, 0.01, 0.01) == 1.0
    assert cap_by_margin(NS(max_volume=lambda s, d: 0.001), "X", "BUY", 5, 0.01, 0.01) == 0.0
    assert cap_by_margin(object(), "X", "BUY", 5, 0.01, 0.01) == 5
