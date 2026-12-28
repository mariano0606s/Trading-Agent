import tomllib
from pathlib import Path
import pytest

from market import window, close
from scanner import scan
from validator import validate
from test_validator import bar, CUT

CFG = tomllib.loads(Path("config.toml").read_text())


def sample():
    return [bar(d.isoformat(), close(d).isoformat()) | {"row":i}
            for i,d in enumerate(window(CUT.date()), 1)]


def result(rows):
    return scan(*validate(rows, CUT, 60), CUT.date(), CFG)[0]


@pytest.mark.parametrize("delta", [-1,0,1])
def test_limits(delta):
    rows = sample()
    for r in rows[:-1]:
        r["volume"] += delta
    rows[-1].update(close=10+delta, adjusted_close=10+delta, low=9, market_cap=2e9+delta, volume=1,
                    ask=20.01+delta*0.001, bid=19.99-delta*0.001)
    decision = result(rows)
    assert decision["dollar_volume_20"] == 50e6 + 20*delta
    assert decision["accepted"] == (delta == 0)
    assert decision["reasons"] == {-1:["liquidity","market_cap","price"],
                                   0:[],1:["spread"]}[delta]


def test_absences_and_universe():
    rows = sample()
    assert "insufficient_history" in result(rows[1:])["reasons"]
    assert "missing_session" in result(rows[:-1])["reasons"]
    rows[-1].update(symbol="NEW", status="suspended")
    assert result(rows)["reasons"] == ["suspended"]
    assert result(rows)["symbol"] == "NEW"
    rows[-1]["status"] = "delisted"
    assert result(rows)["reasons"] == ["delisted"]
    rows[-1]["available_at"] = "2024-03-11T21:00Z"
    assert "delisted" not in result(rows)["reasons"]
