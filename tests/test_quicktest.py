import numpy as np
import pytest

from forexbot.broker import Position, SymbolSpec
from forexbot.quicktest import run_quick_test, summary


class ScriptedBroker:
    """Her islem icin onceden belirlenmis kar dizisi dondurur."""

    def __init__(self, bars, scripts):
        self.bars, self.scripts = bars, list(scripts)
        self.pos, self.profits, self.opened, self.closed = None, [], [], 0

    def spec(self, symbol):
        return SymbolSpec(0.00001, 1.0, 0.01, 100, 0.01, 5)

    def closed_bars(self, symbol, tf, n):
        assert tf == "M1"
        return self.bars

    def open(self, symbol, side, volume, sl, tp, magic):
        assert volume == 0.01
        assert (sl < tp) if side == "BUY" else (sl > tp)
        self.opened.append(side)
        self.profits = list(self.scripts.pop(0))
        self.pos = Position(len(self.opened), side, volume, 1.1)
        return True

    def position(self, symbol, magic):
        if self.pos is None:
            return None
        if not self.profits:          # dizi bitti -> SL/TP ile kapandi say
            self.pos = None
            return None
        self.pos.profit = self.profits.pop(0)
        return self.pos

    def close(self, symbol, pos, magic):
        self.closed += 1
        self.pos = None
        return True


class Clock:
    def __init__(self):
        self.t = 0.0

    def sleep(self, s):
        self.t += s

    def __call__(self):
        return self.t


def run(broker, n, timeout=10):
    c = Clock()
    return run_quick_test(broker, "EURUSD", n, 999, timeout_s=timeout, poll_s=1,
                          sleep=c.sleep, clock=c)


def test_closes_on_first_profit(bars_factory):
    b = ScriptedBroker(bars_factory(np.linspace(1.1, 1.101, 60)),
                       [[-0.2, -0.1, 0.05], [0.3]])
    res = run(b, 2)
    assert [r.reason for r in res] == ["kar", "kar"]
    assert res[0].profit == pytest.approx(0.05) and b.closed == 2


def test_timeout_and_stop_paths(bars_factory):
    b = ScriptedBroker(bars_factory(np.linspace(1.1, 1.099, 60)),
                       [[-0.5] * 50, [-0.3]])
    res = run(b, 2, timeout=5)
    assert res[0].reason == "zaman-asimi" and res[0].profit == -0.5
    assert res[1].reason == "SL/TP" and res[1].profit == -0.3
    assert "2 islem, 0 kazanc" in summary(res)


def test_refuses_when_old_test_position_open(bars_factory):
    b = ScriptedBroker(bars_factory(np.linspace(1.1, 1.101, 60)), [[1.0]])
    b.pos, b.profits = Position(1, "BUY", 0.01, 1.1), [0.0]
    with pytest.raises(RuntimeError):
        run(b, 1)
