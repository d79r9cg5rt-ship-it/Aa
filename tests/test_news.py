import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from forexbot import news
from forexbot.broker import Position, SymbolSpec

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>SEC approves spot Bitcoin ETF launch</title><link>a</link>
<pubDate>Tue, 01 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Major exchange hacked, $200M in ether stolen</title><link>b</link>
<pubDate>Tue, 01 Dec 2026 10:01:00 GMT</pubDate></item>
<item><title>Weather is nice today</title><link>c</link></item>
</channel></rss>"""


def test_parse_and_score():
    items = news.parse_rss(RSS, "X")
    assert [i.link for i in items] == ["a", "b", "c"]
    assert items[0].published == datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
    assert news.score_headline(items[0].title) >= 3
    assert news.score_headline(items[1].title) <= -3
    assert news.score_headline(items[2].title) == 0
    assert news.score_headline("Stock market rally continues") == 0  # kripto degil


class PriceBroker:
    def __init__(self):
        self.p, self.pos, self.opened, self.closed = 100_000.0, None, [], 0

    def price(self, s):
        return self.p

    def closed_bars(self, s, tf, n):
        c = np.linspace(99_000, 100_000, n)
        return pd.DataFrame({"open": c, "high": c + 100, "low": c - 100, "close": c})

    def spec(self, s):
        return SymbolSpec(0.01, 0.01, 0.01, 100, 0.01, 2)

    def equity(self):
        return 100_000.0

    def position(self, s, m):
        return self.pos

    def open(self, s, side, vol, sl, tp, m):
        self.opened.append((side, vol, sl, tp))
        self.pos = Position(1, side, vol, self.p, 10.0)
        return True

    def close(self, s, pos, m):
        self.closed += 1
        self.pos = None
        return True


def make_bot(tmp_path, items, clock, trade=False, broker=None):
    b = broker or PriceBroker()
    bot = news.NewsBot(b, "BTCUSD", 1, trade=trade, log_path=str(tmp_path / "k.csv"),
                       seen_path=str(tmp_path / "s.json"), fetch=lambda: items, clock=clock)
    return bot, b


def test_observe_records_returns_and_ignores_old_and_first_poll(tmp_path):
    t0 = datetime(2026, 12, 1, 10, 2, tzinfo=timezone.utc).timestamp()
    now = [t0]
    old = news.Headline("X", "Bitcoin crash deepens", "old", datetime(2026, 12, 1, 8, tzinfo=timezone.utc))
    items = [old]
    bot, b = make_bot(tmp_path, items, lambda: now[0])
    assert bot.poll() == []                      # ilk tur: sadece goruldu say
    fresh = news.Headline("X", "SEC approves spot Bitcoin ETF launch", "new",
                          datetime(2026, 12, 1, 10, 1, tzinfo=timezone.utc))
    items.append(fresh)
    assert bot.poll() == ["haber +5"] or bot.pending  # puan kac olursa olsun kaydedildi
    assert not b.opened                           # gozlem modu islem acmaz
    for minutes, price in [(5, 100_500), (15, 101_000), (60, 99_000)]:
        now[0] = t0 + minutes * 60
        b.p = price
        bot.poll()
    rows = (tmp_path / "k.csv").read_text().splitlines()
    assert len(rows) == 2 and "getiri_60dk_%" in rows[0]
    assert "0.5" in rows[1] and "-1.0" in rows[1]
    rep = news.report(str(tmp_path / "k.csv"))
    assert "1 haber kaydi" in rep


def test_trade_mode_opens_on_strong_news_and_time_exits(tmp_path):
    t0 = datetime(2026, 12, 1, 10, 2, tzinfo=timezone.utc).timestamp()
    now = [t0]
    items = []
    bot, b = make_bot(tmp_path, items, lambda: now[0], trade=True)
    bot.poll()
    items.append(news.Headline("X", "Exchange hacked, bitcoin stolen in exploit", "h",
                               datetime(2026, 12, 1, 10, 1, tzinfo=timezone.utc)))
    events = bot.poll()
    assert "acildi-SELL" in events
    side, vol, sl, tp = b.opened[0]
    assert sl > 100_000 > tp and vol > 0
    now[0] = t0 + 61 * 60
    bot.poll()
    assert b.closed == 1


def test_seen_is_persisted(tmp_path):
    t = datetime(2026, 12, 1, 10, 2, tzinfo=timezone.utc).timestamp()
    h = news.Headline("X", "Bitcoin ETF approved", "z", datetime(2026, 12, 1, 10, 1, tzinfo=timezone.utc))
    bot, _ = make_bot(tmp_path, [h], lambda: t)
    bot.poll()
    bot2, _ = make_bot(tmp_path, [h], lambda: t)
    assert "z" in bot2.seen


def test_gold_and_euro_scoring_directions():
    g, e = news.PROFILES["altin"], news.PROFILES["euro"]
    assert news.score_for("Missile attack escalates war in the Middle East", g) >= 2
    assert news.score_for("Fed signals rate hikes as dollar rises", g) <= -2
    assert news.score_for("Ceasefire agreed, gold falls", g) <= -2
    assert news.score_for("Football results from the weekend", g) == 0
    assert news.score_for("ECB's Lagarde signals further hikes", e) >= 2
    assert news.score_for("Fed's Powell hints at rate cuts", e) >= 2
    assert news.score_for("Dollar rises after strong data; euro falls", e) <= -2
    assert news.score_for("Bitcoin ETF approved", e) == 0


def test_run_dispatches_world_news_to_gold_not_crypto(tmp_path):
    t = datetime(2026, 12, 1, 10, 2, tzinfo=timezone.utc).timestamp()
    pub = datetime(2026, 12, 1, 10, 1, tzinfo=timezone.utc)
    batches = [[], [news.Headline("BBC World", "Missile attack sparks war fears, crisis deepens", "w", pub),
                    news.Headline("CoinDesk", "Exchange hacked, bitcoin stolen", "c", pub)]]
    brokers = {sym: PriceBroker() for sym in ("BTCUSD", "XAUUSD")}
    bots = [news.NewsBot(brokers[p.symbol], p.symbol, i, trade=True, threshold=p.threshold,
                         profile=p, log_path=str(tmp_path / "k.csv"),
                         seen_path=str(tmp_path / f"s{i}.json"), clock=lambda: t)
            for i, p in enumerate([news.PROFILES["kripto"], news.PROFILES["altin"]])]
    news.run(bots, poll_s=0, sleep=lambda s: None, fetch=lambda: batches.pop(0), max_loops=2)
    assert [o[0] for o in brokers["XAUUSD"].opened] == ["BUY"]   # savas -> altin al
    assert [o[0] for o in brokers["BTCUSD"].opened] == ["SELL"]  # hack -> btc sat


def test_ssl_context_uses_certifi():
    import certifi, ssl
    ctx = news._ssl_context()
    assert isinstance(ctx, ssl.SSLContext) and ctx.verify_mode == ssl.CERT_REQUIRED
