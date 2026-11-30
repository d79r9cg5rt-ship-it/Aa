import numpy as np
import pandas as pd
import pytest


def make_bars(closes, start="2026-01-01", freq="h"):
    closes = np.asarray(closes, dtype=float)
    opens = np.r_[closes[0], closes[:-1]]
    return pd.DataFrame({
        "time": pd.date_range(start, periods=len(closes), freq=freq, tz="UTC"),
        "open": opens,
        "high": np.maximum(opens, closes) + 0.0005,
        "low": np.minimum(opens, closes) - 0.0005,
        "close": closes,
    })


@pytest.fixture
def bars_factory():
    return make_bars


@pytest.fixture(autouse=True)
def _isolated_cwd(tmp_path, monkeypatch):
    """Bot durum.json/STOP dosyalarini depoya degil gecici klasore yazsin."""
    monkeypatch.chdir(tmp_path)
