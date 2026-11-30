import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))

import numpy as np
import pytest

from forexbot.config import Config
from forexbot.oneshot import open_one
from test_bot import FakeBroker, cross_up


def test_opens_in_last_signal_direction_with_requested_risk(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    msg = open_one(b, Config(), 0.30)
    side, vol, sl, tp = b.opened[0]
    assert side == "BUY" and sl < tp
    # 10k bakiye, %30 -> ~3000 risk
    assert "%30" in msg or "%29" in msg


def test_rejects_absurd_risk_and_duplicate(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    with pytest.raises(ValueError):
        open_one(b, Config(), 0.9)
    open_one(b, Config(), 0.3)
    assert "zaten acik" in open_one(b, Config(), 0.3)
    assert len(b.opened) == 1


def test_no_signal_no_trade(bars_factory):
    b = FakeBroker(bars_factory(np.full(120, 1.1)))
    assert "sinyal yok" in open_one(b, Config(), 0.3)
    assert b.opened == []


def test_high_risk_requires_flag():
    with pytest.raises(ValueError):
        Config(risk_per_trade=0.3).validate()
    Config(risk_per_trade=0.3, max_daily_loss=0.9, yuksek_risk=True).validate()
    with pytest.raises(ValueError):
        Config(risk_per_trade=0.6, yuksek_risk=True).validate()
