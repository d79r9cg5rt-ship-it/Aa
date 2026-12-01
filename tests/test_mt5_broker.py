"""MT5 paketi Linux'ta yok; sahte bir mt5 modulu ile baglanti mantigini test ediyoruz."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from forexbot import mt5_broker
from forexbot.mt5_broker import DemoOnlyError, MT5Broker


def fake_mt5(trade_mode=0, init_ok=True):
    sent = []
    m = NS(
        ACCOUNT_TRADE_MODE_DEMO=0, ACCOUNT_TRADE_MODE_REAL=2,
        TIMEFRAME_H1=16385, POSITION_TYPE_BUY=0,
        ORDER_TYPE_BUY=0, ORDER_TYPE_SELL=1, TRADE_ACTION_DEAL=1,
        ORDER_TIME_GTC=0, ORDER_FILLING_FOK=0, ORDER_FILLING_IOC=1,
        ORDER_FILLING_RETURN=2, TRADE_RETCODE_DONE=10009,
        sent=sent, shutdowns=0,
    )
    m.initialize = lambda **kw: init_ok
    m.last_error = lambda: (1, "x")
    m.account_info = lambda: NS(trade_mode=trade_mode, login=1, server="Demo",
                                balance=10_000.0, equity=10_000.0, currency="USD",
                                trade_allowed=True)
    m.terminal_info = lambda: NS(trade_allowed=True)

    def shutdown():
        m.shutdowns += 1
    m.shutdown = shutdown
    m.symbol_select = lambda s, on: True
    m.order_calc_margin = lambda t, s, v, price: 14_500.0 * v
    m.symbol_info = lambda s: NS(filling_mode=2, digits=5)
    m.symbol_info_tick = lambda s: NS(ask=1.10010, bid=1.10000)

    def order_send(req):
        sent.append(req)
        return NS(retcode=10009, order=1, price=req["price"])
    m.order_send = order_send
    rates = np.array([(1_700_000_000 + 3600 * i, 1.1, 1.2, 1.0, 1.1, 5) for i in range(3)],
                     dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"),
                            ("close", "f8"), ("tick_volume", "i8")])
    m.copy_rates_from_pos = lambda sym, tf, pos, n: rates
    return m


def test_refuses_real_account(monkeypatch):
    m = fake_mt5(trade_mode=2)
    monkeypatch.setattr(mt5_broker, "mt5", m)
    with pytest.raises(DemoOnlyError):
        MT5Broker()
    assert m.shutdowns == 1


def test_detects_switch_to_real_account_while_running(monkeypatch):
    m = fake_mt5()
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    m.account_info = lambda: NS(trade_mode=2, trade_allowed=True)
    with pytest.raises(DemoOnlyError):
        b.trading_allowed()


def test_connect_failure_raises(monkeypatch):
    monkeypatch.setattr(mt5_broker, "mt5", fake_mt5(init_ok=False))
    with pytest.raises(RuntimeError):
        MT5Broker()


def test_orders_and_bars(monkeypatch):
    m = fake_mt5()
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    assert b.trading_allowed()
    df = b.closed_bars("EURUSD", "H1", 3)
    assert list(df.columns)[:5] == ["time", "open", "high", "low", "close"]
    assert str(df["time"].dt.tz) == "UTC"
    assert b.open("EURUSD", "BUY", 0.1, 1.098123456, 1.103, 7)
    req = m.sent[-1]
    assert req["price"] == 1.10010 and req["sl"] == 1.09812 and req["type_filling"] == 1
    with pytest.raises(ValueError):
        b.closed_bars("EURUSD", "H2", 3)


def test_no_order_when_market_closed(monkeypatch):
    m = fake_mt5()
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    m.symbol_info_tick = lambda s: NS(ask=0.0, bid=0.0)
    assert not b.open("XAUUSD", "SELL", 1.0, 3700, 3500, 7)
    assert m.sent == []


def test_rejection_reason_is_logged_in_turkish(monkeypatch, caplog):
    m = fake_mt5()
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    m.order_send = lambda req: NS(retcode=10021)
    assert not b.open("XAUUSD", "SELL", 1.0, 3700, 3500, 7)
    assert "FIYAT YOK" in caplog.text


def test_max_volume_uses_free_margin(monkeypatch):
    m = fake_mt5()
    monkeypatch.setattr(mt5_broker, "mt5", m)
    b = MT5Broker()
    m.account_info = lambda: NS(trade_mode=0, margin_free=100_000.0, trade_allowed=True)
    assert b.max_volume("XAUUSD", "BUY") == pytest.approx(100_000 * 0.5 / 14_500)
