"""Strateji araştırması: her strateji x sembol x zaman dilimi icin
verinin ilk 2/3'unde (gelistirme) ve son 1/3'unde (gorulmemis veri) ayri test.

Bir kombinasyon ancak IKI donemde de kriterleri gecerse "GECTI" sayilir.
Cok sayida kombinasyon denendigi icin tek basina "GECTI" kanit degildir;
demo hesapta canli izlemeyle dogrulanmalidir.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import simulate
from .config import Config
from .strategy import STRATEGIES

# Tipik spread'ler (fiyat cinsinden). Gece/haftasonu genis spread sonucu bozmasin diye sabit.
TYPICAL_SPREAD = {
    "EURUSD": 0.00010,
    "GBPUSD": 0.00015,
    "USDJPY": 0.015,
    "AUDUSD": 0.00012,
    "XAUUSD": 0.30,
    # Kripto: broker'a gore cok degisir; listede yoksa broker'in anlik spread'i kullanilir
}

MIN_TRADES = 20      # her donemde en az bu kadar islem
MIN_PF = 1.15        # her donemde en az bu kar faktoru


@dataclass
class Stats:
    trades: int
    win_rate: float
    pf: float
    ret: float      # islem basina %1 risk ile bilesik getiri
    max_dd: float

    @classmethod
    def from_r(cls, rs: list[float], risk: float = 0.01) -> "Stats":
        if not rs:
            return cls(0, 0.0, 0.0, 0.0, 0.0)
        arr = np.asarray(rs)
        gw, gl = arr[arr > 0].sum(), -arr[arr <= 0].sum()
        equity = np.cumprod(1 + risk * arr)
        peak = np.maximum.accumulate(np.r_[1.0, equity])[1:]
        return cls(len(arr), float((arr > 0).mean()), float(gw / gl) if gl else float("inf"),
                   float(equity[-1] - 1), float((1 - equity / peak).max()))

    def passes(self) -> bool:
        return self.trades >= MIN_TRADES and self.pf >= MIN_PF


@dataclass
class Row:
    strategy: str
    symbol: str
    timeframe: str
    dev: Stats
    oos: Stats

    @property
    def passed(self) -> bool:
        return self.dev.passes() and self.oos.passes()


def evaluate(bars: pd.DataFrame, cfg: Config, symbol: str, spread: float,
             strategies: list[str] | None = None) -> list[Row]:
    bars = bars.reset_index(drop=True)
    split_time = bars["time"].iat[int(len(bars) * 2 / 3)]
    rows = []
    for name in strategies or list(STRATEGIES):
        trades = simulate(bars, replace(cfg, strategy=name), spread)
        dev = [t.r for t in trades if t.entry_time < split_time]
        oos = [t.r for t in trades if t.entry_time >= split_time]
        rows.append(Row(name, symbol, cfg.timeframe, Stats.from_r(dev), Stats.from_r(oos)))
    return rows


def format_table(rows: list[Row]) -> str:
    def cell(s: Stats) -> str:
        pf = f"{s.pf:.2f}" if s.pf != float("inf") else " inf"
        return f"{s.trades:>4} {pf:>5} {s.ret:>+7.1%}"

    lines = [
        f"{'':<10}{'':<8}{'':<4}   {'--- gelistirme (ilk 2/3) ---':<20}  {'--- gorulmemis (son 1/3) ---':<20}",
        f"{'Strateji':<10}{'Sembol':<8}{'TF':<4}   {'Isl':>4} {'KarF':>5} {'Getiri':>7}"
        f"   {'Isl':>4} {'KarF':>5} {'Getiri':>7}   Sonuc",
    ]
    for r in sorted(rows, key=lambda r: (not r.passed, -min(r.dev.pf, r.oos.pf))):
        verdict = "GECTI" if r.passed else "-"
        lines.append(f"{r.strategy:<10}{r.symbol:<8}{r.timeframe:<4}   {cell(r.dev)}   {cell(r.oos)}   {verdict}")
    n_pass = sum(r.passed for r in rows)
    lines += [
        "",
        f"Kriter: her iki donemde de en az {MIN_TRADES} islem ve kar faktoru >= {MIN_PF}.",
        f"{n_pass}/{len(rows)} kombinasyon gecti.",
    ]
    if n_pass:
        lines.append("Uyari: Bu kadar kombinasyon denenince bazilari sans eseri gecebilir. "
                     "Gecenleri once demo hesapta haftalarca izleyin.")
    else:
        lines.append("Hicbir kombinasyon gecemedi: bu stratejilerle surekli kar beklenmemeli.")
    return "\n".join(lines)


def pick_portfolio(rows: list[Row]) -> list[dict]:
    """Gecen kombinasyonlardan her sembol icin en saglam olani (iki donemin kotusu en iyi)."""
    best: dict[str, Row] = {}
    for r in rows:
        if not r.passed:
            continue
        score = min(r.dev.pf, r.oos.pf)
        if r.symbol not in best or score > min(best[r.symbol].dev.pf, best[r.symbol].oos.pf):
            best[r.symbol] = r
    return [{"symbol": r.symbol, "strategy": r.strategy, "timeframe": r.timeframe}
            for r in sorted(best.values(), key=lambda r: r.symbol)]


def apply_portfolio(rows: list[Row], settings_path: str) -> str:
    port = pick_portfolio(rows)
    if not port:
        return ("Hicbir kombinasyon gecmedi; ayarlar DEGISTIRILMEDI. "
                "Bot mevcut ayarlarla calismaya devam eder.")
    path = Path(settings_path)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data["portfolio"] = port
    Config(**data).validate()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"{settings_path} guncellendi. Bot su kombinasyonlarla calisacak:"]
    lines += [f"  - {e['symbol']} / {e['strategy']} / {e['timeframe']}" for e in port]
    lines.append("Degisikligin gecerli olmasi icin botu yeniden baslat (durdur.bat, sonra baslat.bat).")
    return "\n".join(lines)
