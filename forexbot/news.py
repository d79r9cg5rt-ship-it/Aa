"""Kripto haber botu: RSS akislarini anlik okur, basliklari puanlar.

Gozlem modu: islem acmaz; her haberden sonra fiyatin 5/15/60 dk'da ne yaptigini kaydeder
(haber_kayit.csv). Boylece "haberle islem kazandirir miydi?" gercek veriyle olculur.
Islem modu: puani esigi gecen haberde haber yonunde islem acar (sadece demo).
"""
from __future__ import annotations

import csv
import email.utils
import json
import logging
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .broker import Broker
from .risk import cap_by_margin, position_size

log = logging.getLogger(__name__)

CRYPTO_FEEDS = {
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
    "Decrypt": "https://decrypt.co/feed",
}
WORLD_FEEDS = {
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "CNBC Economy": "https://www.cnbc.com/id/20910258/device/rss/rss.html",
    "FXStreet": "https://www.fxstreet.com/rss/news",
    "ForexLive": "https://www.forexlive.com/feed/news",
}
FEEDS = {**CRYPTO_FEEDS, **WORLD_FEEDS}
NEWS_MAGIC_OFFSET = 600
HORIZONS = (5, 15, 60)  # dakika
LOG_FILE = "haber_kayit.csv"
SEEN_FILE = "haber_gorulen.json"

# Basit, seffaf anahtar kelime puanlamasi (test etmeden ONCE sabitlendi).
POSITIVE = {
    r"\betf (approv|launch|inflow)": 3, r"\bapprov(e|ed|al)\b": 2, r"\binflows?\b": 1,
    r"\ball[- ]time high\b": 2, r"\brecord high\b": 2, r"\bsurg(e|es|ed|ing)\b": 1,
    r"\brall(y|ies|ied)\b": 1, r"\bbuys?\b.*\bbitcoin\b": 1, r"\badopt(s|ed|ion)\b": 1,
    r"\brate cut\b": 1, r"\bpartnership\b": 1, r"\blist(s|ed|ing)\b": 1,
}
NEGATIVE = {
    r"\bhack(ed|s|er|ers)?\b": -3, r"\bexploit(ed)?\b": -3, r"\bstolen\b": -2,
    r"\bsec (sues|charges)\b": -3, r"\blawsuit\b": -1, r"\bban(s|ned)?\b": -2,
    r"\bcrash(es|ed)?\b": -2, r"\bplung(e|es|ed)\b": -2, r"\boutflows?\b": -1,
    r"\bliquidat(ed|ion|ions)\b": -1, r"\bbankrupt(cy)?\b": -3, r"\bdelist(s|ed|ing)?\b": -2,
    r"\brate hike\b": -1, r"\binsolven(t|cy)\b": -3,
}
ASSET_WORDS = r"\b(bitcoin|btc|crypto|ether|ethereum|eth)\b"

# Altin: guvenli liman + faiz/dolar etkisi
GOLD_RULES = {
    r"\b(war|invasion|missile|airstrike|attack(s|ed)?|conflict|escalat\w*)\b": 2,
    r"\b(crisis|recession|turmoil|panic|default)\b": 2,
    r"\b(rate cuts?|cuts? rates?|dovish|easing)\b": 2,
    r"\b(weak(er)? dollar|dollar (falls|slides|weakens|slumps))\b": 2,
    r"\b(inflation (rises|jumps|surges|hotter)|hot inflation)\b": 1,
    r"\b(central banks? buy\w* gold|gold (rall|surg|jump|soar)\w*)\b": 2,
    r"\b(rate hikes?|hikes? rates?|hawkish|tightening)\b": -2,
    r"\b(strong(er)? dollar|dollar (rises|gains|jumps|strengthens|rallies))\b": -2,
    r"\b(ceasefire|truce|peace (deal|talks|agreement))\b": -2,
    r"\b(gold (fall|slump|drop|tumbl|plung)\w*)\b": -2,
}
GOLD_WORDS = r"\b(gold|xau|fed|federal reserve|powell|dollar|inflation|rates?|war|ceasefire|crisis|recession|geopolitic\w*|treasur\w*|yields?)\b"

# EUR/USD: ECB vs Fed, bolgesel veriler
EUR_RULES = {
    r"\b(ecb|lagarde)\b.*\b(hike|hikes|hawkish|raise\w*)\b": 2,
    r"\b(fed|federal reserve|powell)\b.*\b(cut|cuts|dovish|pause)\b": 2,
    r"\b(euro (rises|gains|jumps|climbs|rallies))\b": 2,
    r"\b(dollar (falls|slides|weakens|slumps))\b": 2,
    r"\b(us|u\.s\.) (jobs|payrolls|gdp|data)\b.*\b(miss|weak|slow\w*|fall\w*)\b": 1,
    r"\b(eurozone|euro area|germany|german)\b.*\b(growth|expands|beats|rebound\w*)\b": 1,
    r"\b(ecb|lagarde)\b.*\b(cut|cuts|dovish|eas\w*)\b": -2,
    r"\b(fed|federal reserve|powell)\b.*\b(hike|hikes|hawkish|raise\w*)\b": -2,
    r"\b(euro (falls|slides|weakens|drops|slumps))\b": -2,
    r"\b(dollar (rises|gains|jumps|strengthens|rallies))\b": -2,
    r"\b(eurozone|euro area|germany|german)\b.*\b(recession|contract\w*|shrink\w*|slump\w*)\b": -1,
    r"\b(us|u\.s\.) (jobs|payrolls|gdp|data)\b.*\b(beat\w*|strong|surg\w*|jump\w*)\b": -1,
}
EUR_WORDS = r"\b(euro|eur|ecb|lagarde|eurozone|euro area|fed|federal reserve|powell|dollar|germany|german)\b"


@dataclass(frozen=True)
class Profile:
    name: str
    symbol: str
    relevance: str
    rules: dict
    feeds: tuple
    threshold: int
    magic_offset: int


PROFILES = {
    "kripto": Profile("Kripto haber", "BTCUSD", ASSET_WORDS, {**POSITIVE, **NEGATIVE},
                      tuple(CRYPTO_FEEDS), 3, 600),
    "altin": Profile("Altin haber", "XAUUSD", GOLD_WORDS, GOLD_RULES, tuple(WORLD_FEEDS), 2, 610),
    "euro": Profile("Euro haber", "EURUSD", EUR_WORDS, EUR_RULES, tuple(WORLD_FEEDS), 2, 620),
}


def score_for(title: str, prof: Profile) -> int:
    t = title.lower()
    if not re.search(prof.relevance, t):
        return 0
    return sum(w for pat, w in prof.rules.items() if re.search(pat, t))


def score_headline(title: str) -> int:
    return score_for(title, PROFILES["kripto"])


@dataclass
class Headline:
    source: str
    title: str
    link: str
    published: datetime | None


def parse_rss(xml_text: str, source: str) -> list[Headline]:
    out = []
    root = ET.fromstring(xml_text)
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or title).strip()
        pub = item.findtext("pubDate")
        dt = None
        if pub:
            try:
                dt = email.utils.parsedate_to_datetime(pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                dt = None
        if title:
            out.append(Headline(source, title, link, dt))
    return out


def _ssl_context():
    """Windows'ta eksik ara sertifikalar yuzunden SSL hatasini onlemek icin certifi kullan."""
    import ssl
    try:
        import certifi  # type: ignore
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


_SSL = None


def fetch_all(timeout: float = 10, names=None) -> list[Headline]:
    global _SSL
    if _SSL is None:
        _SSL = _ssl_context()
    items = []
    for name, url in FEEDS.items():
        if names is not None and name not in names:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (newsbot)"})
            with urllib.request.urlopen(req, timeout=timeout, context=_SSL) as r:
                items += parse_rss(r.read().decode("utf-8", "replace"), name)
        except Exception as e:  # bir kaynak cokse digerleri devam etsin
            log.warning("%s okunamadi: %s", name, e)
    return items


def current_price(broker: Broker, symbol: str) -> float:
    fn = getattr(broker, "price", None)
    if fn:
        return fn(symbol)
    return float(broker.closed_bars(symbol, "M1", 2)["close"].iat[-1])


@dataclass
class Pending:
    row: dict
    t0: float
    p0: float
    due: list = field(default_factory=lambda: list(HORIZONS))


class NewsBot:
    def __init__(self, broker: Broker, symbol: str, magic: int, trade: bool = False,
                 risk: float = 0.01, threshold: int = 3, max_age_min: float = 10,
                 hold_min: float = 60, log_path: str = LOG_FILE, seen_path: str = SEEN_FILE,
                 fetch: Callable[[], list[Headline]] = fetch_all,
                 clock: Callable[[], float] = time.time,
                 profile: Profile | None = None):
        self.profile = profile or PROFILES["kripto"]
        self.b, self.symbol, self.magic = broker, symbol, magic
        self.trade, self.risk, self.threshold = trade, risk, threshold
        self.max_age_min, self.hold_min = max_age_min, hold_min
        self.log_path, self.seen_path = Path(log_path), Path(seen_path)
        self.fetch, self.clock = fetch, clock
        self.seen: set[str] = set(json.loads(self.seen_path.read_text())) if self.seen_path.exists() else set()
        self.pending: list[Pending] = []
        self.opened_at: float | None = None
        self.first_poll = True

    # --- kayit ---
    def _write(self, row: dict) -> None:
        new = not self.log_path.exists()
        with self.log_path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(row))
            if new:
                w.writeheader()
            w.writerow(row)

    def _save_seen(self) -> None:
        self.seen_path.write_text(json.dumps(sorted(self.seen)[-5000:]))

    # --- tek tur ---
    def poll(self, items: list[Headline] | None = None) -> list[str]:
        events = []
        now = self.clock()
        fresh = []
        if items is None:
            items = self.fetch()
        for h in items:
            if h.source not in self.profile.feeds and h.source in FEEDS:
                continue
            if h.link in self.seen:
                continue
            self.seen.add(h.link)
            age = (now - h.published.timestamp()) / 60 if h.published else None
            # ilk turda eski haberleri sadece "goruldu" say; tepki verme
            if self.first_poll or age is None or age > self.max_age_min:
                continue
            fresh.append((h, age))
        self.first_poll = False
        self._save_seen()

        for h, age in fresh:
            s = score_for(h.title, self.profile)
            if s == 0:
                continue
            p0 = current_price(self.b, self.symbol)
            row = {"enstruman": self.symbol, "zaman": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
                   "kaynak": h.source, "baslik": h.title[:200], "puan": s,
                   "gecikme_dk": round(age, 1), "fiyat": p0}
            log.info("%s HABER [%+d] %s: %s (%.1f dk once)", self.symbol, s, h.source, h.title, age)
            events.append(f"haber {s:+d}")
            self.pending.append(Pending(row, now, p0))
            if self.trade and abs(s) >= self.threshold:
                events.append(self._open("BUY" if s > 0 else "SELL", p0))

        self._update_pending(now)
        self._time_exit(now)
        return events

    def _update_pending(self, now: float) -> None:
        for p in list(self.pending):
            while p.due and now - p.t0 >= p.due[0] * 60:
                m = p.due.pop(0)
                price = current_price(self.b, self.symbol)
                sign = 1 if p.row["puan"] > 0 else -1
                p.row[f"getiri_{m}dk_%"] = round(sign * (price - p.p0) / p.p0 * 100, 3)
            if not p.due:
                self._write(p.row)
                self.pending.remove(p)

    def _open(self, side: str, price: float) -> str:
        if self.b.position(self.symbol, self.magic):
            return "zaten-acik"
        bars = self.b.closed_bars(self.symbol, "M5", 50)
        prev = bars["close"].shift(1)
        tr = (bars["high"] - bars["low"]).combine((bars["high"] - prev).abs(), max).combine(
            (bars["low"] - prev).abs(), max)
        atr = float(tr.tail(14).mean())
        d = 1 if side == "BUY" else -1
        sl, tp = price - d * 2 * atr, price + d * 3 * atr
        spec = self.b.spec(self.symbol)
        vol = position_size(self.b.equity(), self.risk, abs(price - sl), spec.tick_size,
                            spec.tick_value, spec.vol_min, spec.vol_max, spec.vol_step)
        vol = cap_by_margin(self.b, self.symbol, side, vol, spec.vol_min, spec.vol_step)
        if vol <= 0:
            return "lot-sifir"
        if self.b.open(self.symbol, side, vol, sl, tp, self.magic):
            self.opened_at = self.clock()
            log.info("HABER ISLEMI: %s %s lot=%.2f SL=%.2f TP=%.2f", side, self.symbol, vol, sl, tp)
            return f"acildi-{side}"
        return "acma-hatasi"

    def _time_exit(self, now: float) -> None:
        if self.opened_at is None:
            return
        pos = self.b.position(self.symbol, self.magic)
        if pos is None:
            self.opened_at = None
        elif now - self.opened_at >= self.hold_min * 60 and self.b.close(self.symbol, pos, self.magic):
            log.info("Haber islemi %d dk doldu, kapatildi: %.2f", self.hold_min, pos.profit)
            self.opened_at = None


def run(bots: list[NewsBot] | NewsBot, poll_s: float = 30,
        sleep: Callable[[float], None] = time.sleep, fetch: Callable[[], list[Headline]] | None = None,
        max_loops: int | None = None) -> None:
    bots = bots if isinstance(bots, list) else [bots]
    if fetch is None:   # sadece calisan enstrumanlarin kaynaklarini indir
        needed = {f for b in bots for f in b.profile.feeds}
        fetch = lambda: fetch_all(names=needed)
    log.info("Haber botu basladi: %s (mod=%s). Durdurmak icin Ctrl+C.",
             ", ".join(b.symbol for b in bots), "ISLEM" if bots[0].trade else "GOZLEM")
    loops = 0
    while max_loops is None or loops < max_loops:
        loops += 1
        try:
            items = fetch()      # her turda tek indirme, tum enstrumanlara dagit
        except Exception:
            log.exception("Haberler indirilemedi")
            items = []
        for bot in bots:
            try:
                bot.poll(items)
            except Exception:
                log.exception("%s haber turu hata verdi, devam ediliyor", bot.symbol)
        sleep(poll_s)


def report(log_path: str = LOG_FILE) -> str:
    p = Path(log_path)
    if not p.exists():
        return "Henuz kayit yok. Gozlem modunu birkac gun calistirin."
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    if not rows:
        return "Henuz kayit yok."
    lines = [f"{len(rows)} haber kaydi (puanli). Haber yonunde islem acilsaydi ortalama getiri:",
             f"{'Grup':<16}{'Adet':>6}" + "".join(f"{f'{m} dk':>10}" for m in HORIZONS)]
    groups = {}
    for sym in sorted({r.get("enstruman", "BTCUSD") for r in rows}):
        rs = [r for r in rows if r.get("enstruman", "BTCUSD") == sym]
        groups[f"{sym} guclu"] = [r for r in rs if abs(int(r["puan"])) >= 3]
        groups[f"{sym} hepsi"] = rs
    for name, rs in groups.items():
        if not rs:
            continue
        cells = []
        for m in HORIZONS:
            vals = [float(r[f"getiri_{m}dk_%"]) for r in rs if r.get(f"getiri_{m}dk_%")]
            cells.append(f"{sum(vals) / len(vals):>+9.3f}%" if vals else f"{'-':>10}")
        lines.append(f"{name:<16}{len(rs):>6}" + "".join(cells))
    lines += ["", "Pozitif degerler: haber yonunde fiyat hareket etmis (haberle islem kazandirabilirdi).",
              "Spread'i (BTC'de genelde ~%0.02-0.05) gecmeyen getiri pratikte kazandirmaz.",
              "En az 50-100 haber kaydi olmadan karar vermeyin."]
    return "\n".join(lines)
