from forexbot import scanner


class FakeEx:
    def __init__(self, tickers):
        self.t = tickers

    def fetch_ticker(self, sym):
        if sym not in self.t:
            raise Exception("no symbol")
        return self.t[sym]


def test_fetch_converts_try_and_skips_missing(tmp_path):
    exs = {
        "a": FakeEx({"BTC/USDT": {"bid": 99_990, "ask": 100_010}}),
        "b": FakeEx({"BTC/USD": {"bid": 100_090, "ask": 100_110}}),
        "tr": FakeEx({"BTC/TRY": {"bid": 4_000_000, "ask": 4_000_800},
                      "USDT/TRY": {"bid": 39.9, "ask": 40.1}}),
        "broken": FakeEx({}),
    }
    q = scanner.fetch_quotes(lambda eid: exs.get(eid),
                             [("a", ["BTC/USDT"]), ("b", ["BTC/USDT", "BTC/USD"]),
                              ("tr", ["BTC/TRY"]), ("broken", ["BTC/USDT"]), ("yok", ["X"])])
    assert [x.exchange for x in q] == ["a", "b", "tr"]
    assert abs(q[2].mid - 100_010) < 1          # 4_000_400 / 40
    t = scanner.table(q)
    assert "Medyan" in t and "En ucuz alis: a" in t and "En pahali satis: b" in t
    scanner.save(q, str(tmp_path / "p.csv"))
    assert len((tmp_path / "p.csv").read_text().splitlines()) == 4
    assert "alinamadi" in scanner.table([])
