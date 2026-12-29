from datetime import date
import pytest
from intraday import grid, contexts


def panel():
    return [dict(end=t.isoformat(),available=t.isoformat(),kind="US_STOCK",symbol="SIM",
                 open=100,high=101,low=99,close=100,volume=100,spy=500,sector=200,
                 vix=18,breadth=.5,corr=.3,event=False)
            for day in (4,5,6,7) for t in grid(date(2024,3,day))]


def test_context():
    rows = panel()
    assert len(grid(date(2024,11,29))) == 14
    assert contexts(rows)[:78] == contexts(rows[:78])
    f = contexts(rows)
    assert f[54] is None and f[55]["rvol"] == 1 and f[55]["z"] is None
    rows[56]["volume"] = 200
    assert contexts(rows)[56]["rvol"] == 2


@pytest.mark.parametrize("key,value",[("symbol","SPY"),("event",None),("close",0),
                                       ("available","2024-03-04T21:01Z")])
def test_invalid(key,value):
    rows = panel()
    rows[0][key] = value
    with pytest.raises(ValueError):
        contexts(rows)


def test_missing():
    rows = panel()
    with pytest.raises(ValueError):
        contexts(rows[:2]+rows[3:])
