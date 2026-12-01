import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from datetime import date
from types import SimpleNamespace as NS

from forexbot import mt5_broker
from forexbot.bot import Bot
from forexbot.config import Config
from forexbot.mt5_broker import MT5Broker
from forexbot.report import build_report
from forexbot.risk import DailyLossGuard
from test_bot import NOW, FakeBroker, cross_up
from test_mt5_broker import fake_mt5

CFG = Config(portfolio=[{"symbol": "XAUUSD", "strategy": "donchian", "timeframe": "H4"}])


def d(magic, pnl, closing=True, sym="XAUUSD"):
    return {"time": 0, "symbol": sym, "magic": magic, "closing": closing, "pnl": pnl}


def test_report_splits_bots():
    deals = [d(CFG.magic + 700, 900), d(CFG.magic + 700, -1100), d(CFG.magic + 700, 0, False),
             d(CFG.magic + 1, 400), d(CFG.magic + 900, -0.1, sym="EURUSD")]
    r = build_report(deals, CFG)
    assert "Scalp (M1)" in r and "XAUUSD/donchian/H4" in r and "Hizli test" in r
    scalp = next(l for l in r.splitlines() if l.startswith("Scalp"))
    assert "50%" in scalp and "0.82" in scalp and "-200" in scalp
    assert "Toplam kar/zarar: +199.90" in r
    assert build_report([], CFG) == "Bu donemde islem yok."


def test_own_guard_ignores_other_bots():
    g = DailyLossGuard(0.03)
    t = date(2026, 12, 1)
    assert g.check_own(t, 100_000, 0)
    assert g.check_own(t, 90_000, -500)        # hesap %10 dustu ama bu bot sadece -500
    assert not g.check_own(t, 90_000, -3_100)  # bu botun kendi kaybi %3'u gecti


def test_bot_uses_own_pnl_when_available(bars_factory):
    b = FakeBroker(cross_up(bars_factory))
    b._equity = 80_000                     # baska bot hesabi eritmis olsun
    b.pnl_since = lambda sym, magic, since: 0.0
    bot = Bot(b, Config())
    bot.guard.check_own(NOW.date(), 100_000, 0)   # gun basi 100k
    assert bot.step(NOW) == "acildi-BUY"


def test_mt5_deals_and_pnl(monkeypatch):
    m = fake_mt5()
    m.history_deals_get = lambda a, b: [
        NS(time=1, symbol="XAUUSD", magic=5, entry=0, profit=0.0, swap=0.0, commission=-1.0, fee=0.0),
        NS(time=2, symbol="XAUUSD", magic=5, entry=1, profit=50.0, swap=-0.5, commission=-1.0, fee=0.0),
        NS(time=3, symbol="", magic=0, entry=0, profit=100000.0, swap=0, commission=0, fee=0),
        NS(time=4, symbol="XAUUSD", magic=6, entry=1, profit=-20.0, swap=0, commission=0, fee=0),
    ]
    m.positions_get = lambda symbol=None: []
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    deals = b.deals(None)
    assert len(deals) == 3 and sum(x["closing"] for x in deals) == 2
    assert b.pnl_since("XAUUSD", 5, None) == 47.5


def test_old_account_level_trip_is_cleared_by_own_check():
    g = DailyLossGuard(0.03)
    t = date(2026, 12, 1)
    g.restore({"day": "2026-12-01", "start_equity": 100_000, "tripped": True})
    assert g.check_own(t, 91_000, 0)          # baska botun kaybi, bu bot serbest
    assert not g.check_own(t, 91_000, -3_500)
    g2 = DailyLossGuard(0.03)
    g2.restore(g.to_dict())
    assert not g2.check_own(t, 91_000, 0)     # kendi kaybiyla tetiklendiyse gun boyu kapali
