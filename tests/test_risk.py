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
