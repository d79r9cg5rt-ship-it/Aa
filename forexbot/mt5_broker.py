"""MetaTrader 5 baglantisi. Sadece Windows'ta, MT5 terminali acikken calisir.

GUVENLIK: Hesap DEMO degilse baglanti reddedilir.
"""
from __future__ import annotations

import logging
import os

import pandas as pd

from .broker import Position, SymbolSpec
from .strategy import Side

log = logging.getLogger(__name__)

try:
    import MetaTrader5 as mt5  # type: ignore
except ImportError:  # Linux/Mac'te paket yok
    mt5 = None

from .config import TIMEFRAME_MINUTES as TIMEFRAMES


# MT5 islem sunucusu donus kodlari (en sik gorulenler)
RETCODE_TR = {
    10004: "fiyat degisti (requote), tekrar denenecek",
    10006: "emir reddedildi",
    10013: "gecersiz emir",
    10014: "gecersiz lot",
    10015: "gecersiz fiyat",
    10016: "gecersiz stop-loss/take-profit (fiyata cok yakin olabilir)",
    10017: "bu hesapta islem kapali",
    10018: "PIYASA KAPALI",
    10019: "TEMINAT (bakiye) YETERSIZ",
    10021: "FIYAT YOK - piyasa kapali (altin her gece ~1 saat kapanir; hafta sonu da kapali)",
    10027: "MT5'te Algo Trading kapali",
    10030: "desteklenmeyen emir doldurma tipi",
}


class DemoOnlyError(RuntimeError):
    pass


class MT5Broker:
    def __init__(self) -> None:
        if mt5 is None:
            raise RuntimeError(
                "MetaTrader5 paketi yok. Windows'ta: pip install MetaTrader5"
            )
        self._kwargs: dict = {}
        if os.environ.get("MT5_PATH"):  # terminal64.exe yolu (opsiyonel)
            self._kwargs["path"] = os.environ["MT5_PATH"]
        if os.environ.get("MT5_LOGIN"):
            self._kwargs.update(
                login=int(os.environ["MT5_LOGIN"]),
                password=os.environ.get("MT5_PASSWORD", ""),
                server=os.environ.get("MT5_SERVER", ""),
            )
        self._connect()

    def _connect(self) -> None:
        if not mt5.initialize(**self._kwargs):
            raise RuntimeError(f"MT5'e baglanilamadi: {mt5.last_error()}. MT5 acik mi?")
        info = mt5.account_info()
        if info is None:
            raise RuntimeError("Hesap bilgisi alinamadi. MT5'te giris yaptin mi?")
        if info.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            mt5.shutdown()
            raise DemoOnlyError(
                "Bu hesap DEMO degil. Bot sadece demo hesapta calisir, durduruldu."
            )
        log.info("Demo hesaba baglanildi: %s (%s) bakiye=%.2f %s",
                 info.login, info.server, info.balance, info.currency)

    def reconnect(self) -> None:
        log.warning("MT5'e yeniden baglaniliyor...")
        mt5.shutdown()
        self._connect()

    def trading_allowed(self) -> bool:
        term, acc = mt5.terminal_info(), mt5.account_info()
        if term is None or acc is None:
            raise RuntimeError(f"MT5 baglantisi yok: {mt5.last_error()}")
        if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise DemoOnlyError("Hesap DEMO degil! Bot durduruluyor.")
        return bool(term.trade_allowed and acc.trade_allowed)

    # --- veri ---
    def closed_bars(self, symbol: str, timeframe: str, count: int) -> pd.DataFrame:
        if timeframe not in TIMEFRAMES:
            raise ValueError(f"Gecersiz zaman dilimi: {timeframe}")
        tf = getattr(mt5, f"TIMEFRAME_{timeframe}")
        mt5.symbol_select(symbol, True)
        # pos=1: 0. mum henuz kapanmamis olan, onu almiyoruz
        rates = mt5.copy_rates_from_pos(symbol, tf, 1, count)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"{symbol} verisi alinamadi: {mt5.last_error()}")
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        return df[["time", "open", "high", "low", "close", "tick_volume"]]

    def price(self, symbol: str) -> float:
        mt5.symbol_select(symbol, True)
        tick = mt5.symbol_info_tick(symbol)
        if tick is None or tick.bid <= 0:
            raise RuntimeError(f"{symbol} fiyati alinamadi (sembol yok ya da piyasa kapali)")
        return (tick.bid + tick.ask) / 2

    def current_spread(self, symbol: str) -> float:
        tick = mt5.symbol_info_tick(symbol)
        return float(tick.ask - tick.bid)

    def max_volume(self, symbol: str, side: Side, share: float = 0.5) -> float:
        """Serbest teminatin `share` kadariyla acilabilecek en buyuk lot."""
        tick = mt5.symbol_info_tick(symbol)
        acc = mt5.account_info()
        order_type = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
        price = tick.ask if side == "BUY" else tick.bid
        per_lot = mt5.order_calc_margin(order_type, symbol, 1.0, price)
        if not per_lot or per_lot <= 0 or acc is None:
            return float("inf")
        return acc.margin_free * share / per_lot

    def deals(self, since, until=None) -> list[dict]:
        """Hesaptaki islem kayitlari (bot raporu icin sade sozluk listesi)."""
        from datetime import datetime, timedelta, timezone
        until = until or datetime.now(timezone.utc) + timedelta(days=1)
        out = []
        for d in mt5.history_deals_get(since, until) or ():
            if d.symbol == "":          # para yatirma vb.
                continue
            out.append({
                "time": d.time, "symbol": d.symbol, "magic": d.magic,
                "closing": d.entry in (1, 2, 3),   # OUT, INOUT, OUT_BY
                "pnl": d.profit + d.swap + d.commission + getattr(d, "fee", 0.0),
            })
        return out

    def pnl_since(self, symbol: str, magic: int, since) -> float:
        """Bu botun (sembol+magic) `since`'ten beri gerceklesen + acik kar/zarari."""
        realized = sum(d["pnl"] for d in self.deals(since)
                       if d["magic"] == magic and d["symbol"] == symbol)
        pos = self.position(symbol, magic)
        return realized + (pos.profit if pos else 0.0)

    def equity(self) -> float:
        return float(mt5.account_info().equity)

    def spec(self, symbol: str) -> SymbolSpec:
        if not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"Sembol bulunamadi: {symbol}")
        s = mt5.symbol_info(symbol)
        return SymbolSpec(s.trade_tick_size, s.trade_tick_value,
                          s.volume_min, s.volume_max, s.volume_step, s.digits)

    def position(self, symbol: str, magic: int) -> Position | None:
        for p in mt5.positions_get(symbol=symbol) or ():
            if p.magic == magic:
                side: Side = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
                return Position(p.ticket, side, p.volume, p.price_open, float(p.profit))
        return None

    # --- emirler ---
    def _filling(self, symbol: str) -> int:
        mode = mt5.symbol_info(symbol).filling_mode
        if mode & 1:
            return mt5.ORDER_FILLING_FOK
        if mode & 2:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN

    def _send(self, request: dict) -> bool:
        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = getattr(result, "retcode", None)
            reason = RETCODE_TR.get(code, "bilinmeyen sebep")
            log.error("Emir reddedildi (kod %s: %s). Ayrinti: %s / %s",
                      code, reason, result, mt5.last_error())
            return False
        log.info("Emir tamam: ticket=%s fiyat=%s", result.order, result.price)
        return True

    def _has_prices(self, symbol: str):
        tick = mt5.symbol_info_tick(symbol)
        if tick is None or tick.bid <= 0 or tick.ask <= 0:
            log.warning("%s icin fiyat yok: piyasa kapali (gunluk ara ya da hafta sonu). Emir gonderilmedi.",
                        symbol)
            return None
        return tick

    def open(self, symbol: str, side: Side, volume: float, sl: float, tp: float, magic: int) -> bool:
        tick = self._has_prices(symbol)
        if tick is None:
            return False
        digits = mt5.symbol_info(symbol).digits
        return self._send({
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL,
            "price": tick.ask if side == "BUY" else tick.bid,
            "sl": round(sl, digits),
            "tp": round(tp, digits),
            "deviation": 20,
            "magic": magic,
            "comment": "forexbot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._filling(symbol),
        })

    def close(self, symbol: str, pos: Position, magic: int) -> bool:
        tick = self._has_prices(symbol)
        if tick is None:
            return False
        return self._send({
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": pos.volume,
            "type": mt5.ORDER_TYPE_SELL if pos.side == "BUY" else mt5.ORDER_TYPE_BUY,
            "position": pos.ticket,
            "price": tick.bid if pos.side == "BUY" else tick.ask,
            "deviation": 20,
            "magic": magic,
            "comment": "forexbot kapat",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._filling(symbol),
        })

    def shutdown(self) -> None:
        mt5.shutdown()
