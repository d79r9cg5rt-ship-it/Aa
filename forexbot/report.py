"""Bot bazinda islem raporu: her magic numarasini bir bota esler."""
from __future__ import annotations

from collections import defaultdict

from .config import Config

OFFSET_NAMES = {600: "Haber: BTCUSD", 610: "Haber: XAUUSD", 620: "Haber: EURUSD", 700: "Scalp (M1)", 800: "Tek islem", 900: "Hizli test"}


def bot_names(cfg: Config) -> dict[int, str]:
    names = {cfg.magic: f"{cfg.symbol}/{cfg.strategy}/{cfg.timeframe}"}
    for e in cfg.entries():
        names[e.magic] = f"{e.symbol}/{e.strategy}/{e.timeframe}"
    for off, n in OFFSET_NAMES.items():
        names[cfg.magic + off] = n
    names[0] = "Elle acilan"
    return names


def build_report(deals: list[dict], cfg: Config) -> str:
    names = bot_names(cfg)
    groups: dict[str, dict] = defaultdict(lambda: {"pnl": 0.0, "closes": []})
    for d in deals:
        g = groups[names.get(d["magic"], f"Bilinmeyen (magic {d['magic']})")]
        g["pnl"] += d["pnl"]
        if d["closing"]:
            g["closes"].append(d["pnl"])
    if not groups:
        return "Bu donemde islem yok."
    lines = [f"{'Bot':<26}{'Islem':>6}{'Kazanan':>9}{'Ort.kazanc':>12}{'Ort.kayip':>11}"
             f"{'KarF':>6}{'Toplam':>12}"]
    total = 0.0
    for name, g in sorted(groups.items(), key=lambda kv: kv[1]["pnl"]):
        c = g["closes"]
        wins = [x for x in c if x > 0]
        losses = [x for x in c if x <= 0]
        pf = sum(wins) / -sum(losses) if losses and sum(losses) < 0 else float("inf")
        aw = sum(wins) / len(wins) if wins else 0.0
        al = sum(losses) / len(losses) if losses else 0.0
        wr = f"{len(wins) / len(c):.0%}" if c else "-"
        pf_s = f"{pf:.2f}" if pf != float("inf") else "-"
        lines.append(f"{name:<26}{len(c):>6}{wr:>9}{aw:>12,.0f}{al:>11,.0f}{pf_s:>6}{g['pnl']:>+12,.0f}")
        total += g["pnl"]
    lines += ["", f"Toplam kar/zarar: {total:+,.2f}",
              "KarF (kar faktoru) 1'in altindaysa o bot bu donemde zarar etmis demektir."]
    return "\n".join(lines)
