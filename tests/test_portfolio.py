import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import json

import pytest

from forexbot.bot import Bot, run_bots
from forexbot.config import Config
from forexbot.research import Row, Stats, apply_portfolio, pick_portfolio
from test_bot import NOW, FakeBroker, cross_up

PORT = [
    {"symbol": "XAUUSD", "strategy": "donchian", "timeframe": "H4"},
    {"symbol": "eurusd", "strategy": "rsi2", "timeframe": "h1"},
]


def test_entries_get_unique_magic_and_state():
    cfg = Config(portfolio=PORT)
    cfg.validate()
    es = cfg.entries()
    assert [(e.symbol, e.strategy, e.timeframe) for e in es] == [
        ("XAUUSD", "donchian", "H4"), ("EURUSD", "rsi2", "H1")]
    assert len({e.magic for e in es}) == 2 and len({e.state_file for e in es}) == 2
    assert all(e.portfolio == [] for e in es)
    assert Config().entries()[0].symbol == "EURUSD"


@pytest.mark.parametrize("bad", [
    [{"symbol": "EURUSD", "strategy": "sihir", "timeframe": "H1"}],
    [{"symbol": "EURUSD", "strategy": "rsi2", "timeframe": "H2"}],
    [{"symbol": "EURUSD", "strategy": "rsi2"}],
    [{"symbol": "EURUSD", "strategy": "rsi2", "timeframe": "H1"},
     {"symbol": "eurusd", "strategy": "donchian", "timeframe": "H4"}],
])
def test_invalid_portfolio_rejected(bad):
    with pytest.raises(ValueError):
        Config(portfolio=bad).validate()


def test_run_bots_trades_each_symbol_once(tmp_path, bars_factory):
    broker = FakeBroker(cross_up(bars_factory))
    cfgs = [Config(symbol="EURUSD", magic=1, state_file="a.json", poll_seconds=0),
            Config(symbol="GBPUSD", magic=2, state_file="b.json", poll_seconds=0)]
    positions = {}
    broker.position = lambda symbol, magic: positions.get(magic)

    def open_(symbol, side, volume, sl, tp, magic):
        positions[magic] = object()
        broker.opened.append(symbol)
        return True
    broker.open = open_
    run_bots([Bot(broker, c) for c in cfgs], max_loops=3)
    assert broker.opened == ["EURUSD", "GBPUSD"]


def _row(sym, strat, dev_pf, oos_pf, n=30):
    mk = lambda pf: Stats(n, 0.5, pf, 0.1, 0.05)
    return Row(strat, sym, "H4", mk(dev_pf), mk(oos_pf))


def test_pick_portfolio_one_per_symbol_best_worst_case():
    rows = [_row("XAUUSD", "donchian", 1.5, 1.2), _row("XAUUSD", "ema_cross", 2.0, 1.16),
            _row("XAUUSD", "rsi2", 3.0, 1.30), _row("EURUSD", "rsi2", 1.3, 0.9),
            _row("GBPUSD", "donchian", 1.3, 1.3, n=10)]
    assert pick_portfolio(rows) == [{"symbol": "XAUUSD", "strategy": "rsi2", "timeframe": "H4"}]


def test_apply_portfolio_keeps_other_settings(tmp_path):
    p = tmp_path / "ayarlar.json"
    p.write_text(json.dumps({"risk_per_trade": 0.005}))
    msg = apply_portfolio([_row("XAUUSD", "donchian", 1.5, 1.3)], str(p))
    data = json.loads(p.read_text())
    assert data["risk_per_trade"] == 0.005
    assert data["portfolio"][0]["symbol"] == "XAUUSD"
    assert "XAUUSD" in msg
    assert Config.load(p).entries()[0].strategy == "donchian"


def test_apply_portfolio_does_nothing_when_none_pass(tmp_path):
    p = tmp_path / "ayarlar.json"
    p.write_text("{}")
    msg = apply_portfolio([_row("EURUSD", "rsi2", 0.9, 0.8)], str(p))
    assert "DEGISTIRILMEDI" in msg and json.loads(p.read_text()) == {}
