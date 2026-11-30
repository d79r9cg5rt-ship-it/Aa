from datetime import datetime, timezone

import numpy as np

from forexbot.bot import Bot
from forexbot.broker import Position, SymbolSpec
from forexbot.config import Config


class FakeBroker:
    def __init__(self, bars, equity=10_000.0):
        self.bars = bars
        self._equity = equity
        self.pos = None
        self.opened, self.closed = [], []

    def closed_bars(self, symbol, timeframe, count):
        return self.bars.tail(count)

    def equity(self):
        return self._equity

    def spec(self, symbol):
        return SymbolSpec(0.00001, 1.0, 0.01, 100, 0.01, 5)

    def position(self, symbol, magic):
        return self.pos

    def open(self, symbol, side, volume, sl, tp, magic):
        self.opened.append((side, volume, sl, tp))
        self.pos = Position(len(self.opened), side, volume, 1.0)
        return True

    def close(self, symbol, pos, magic):
        self.closed.append(pos)
        self.pos = None
        return True


NOW = datetime(2026, 1, 10, tzinfo=timezone.utc)


def cross_up(bars_factory):
    closes = np.r_[np.linspace(1.20, 1.10, 120), np.linspace(1.10, 1.16, 40)]
    ind_bars = bars_factory(closes)
    # sinyalin olustugu ilk muma kadar kes
    from forexbot.strategy import add_indicators, signal_at
    ind = add_indicators(ind_bars, Config())
    i = next(i for i in range(len(ind)) if signal_at(ind, i, Config()))
    return ind_bars.iloc[: i + 1]


def test_opens_buy_with_sl_tp(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    assert Bot(b, Config()).step(NOW) == "acildi-BUY"
    side, vol, sl, tp = b.opened[0]
    assert side == "BUY" and vol > 0 and sl < tp


def test_same_bar_is_not_traded_twice(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    bot = Bot(b, Config())
    bot.step(NOW)
    assert bot.step(NOW) == "yeni-mum-yok"
    assert len(b.opened) == 1


def test_reverses_opposite_position(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    b.pos = Position(99, "SELL", 0.1, 1.15)
    assert Bot(b, Config()).step(NOW) == "acildi-BUY"
    assert b.closed[0].ticket == 99


def test_daily_loss_closes_and_blocks(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    bot = Bot(b, Config())
    bot.step(NOW)
    b._equity = 9_600  # -%4
    assert bot.step(NOW) == "gunluk-limit"
    assert b.pos is None and len(b.opened) == 1


def test_stop_file(tmp_path, bars_factory):
    cfg = Config(stop_file=str(tmp_path / "STOP"))
    bot = Bot(FakeBroker(cross_up(bars_factory)), cfg)
    assert not bot.stop_requested()
    (tmp_path / "STOP").touch()
    assert bot.stop_requested()


def test_state_survives_restart(bars_factory):
    """Yeniden baslayan bot ayni mumda ikinci islem acmamali, gunluk limiti unutmamali."""
    b = FakeBroker(cross_up(bars_factory))
    bot = Bot(b, Config())
    assert bot.step(NOW) == "acildi-BUY"
    b.pos = None  # pozisyon SL'den kapanmis olsun
    restarted = Bot(b, Config())
    assert restarted.step(NOW) == "yeni-mum-yok"
    assert len(b.opened) == 1

    b._equity = 9_500
    assert restarted.step(NOW) == "gunluk-limit"
    b._equity = 10_000
    assert Bot(b, Config()).step(NOW) == "gunluk-limit"  # restart sonrasi da kapali


def test_corrupt_state_file_is_ignored(bars_factory):
    open("durum.json", "w").write("{bozuk")
    b = FakeBroker(cross_up(bars_factory))
    assert Bot(b, Config()).step(NOW) == "acildi-BUY"


def test_no_trades_when_algo_trading_disabled(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    b.trading_allowed = lambda: False
    assert Bot(b, Config()).step(NOW) == "algo-trading-kapali"
    assert b.opened == []


def test_run_stops_on_non_demo_account(bars_factory):
    import pytest
    from forexbot.mt5_broker import DemoOnlyError

    b = FakeBroker(cross_up(bars_factory))

    def boom():
        raise DemoOnlyError("canli hesap")
    b.trading_allowed = boom
    with pytest.raises(DemoOnlyError):
        Bot(b, Config(poll_seconds=0)).run()
    assert b.opened == []
