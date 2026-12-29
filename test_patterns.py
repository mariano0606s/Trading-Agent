import pytest
from patterns import Rules, long_signal, plan

RULES = Rules()
F = dict(ema=99,slope=.1,hour=.01,atr=1,mean=104,high=101,low=95,rs=.01,sector_rs=.01,rvol=2)
BARS = [dict(close=100,volume=200),dict(close=99,volume=100,high=101,low=98),
        dict(close=102,event=False)]


@pytest.mark.parametrize("name",["P","B","M"])
def test_long(name):
    assert long_signal(name,BARS,F,{"z":-2.1},RULES) == "signal"
    p = plan(name,1,*BARS[1:],F,RULES)
    assert p["stop"] < 102 < p["target"]
    assert p["target"] == (104 if name=="M" else 102+2*(102-p["stop"]))


def test_boundaries():
    assert long_signal("B",BARS,F|{"rvol":1.5},{"z":0},RULES) == "volume"
    assert long_signal("M",BARS,F,{"z":-2},RULES) == "deviation"
    assert long_signal("P",BARS,F|{"sector_rs":0},{"z":0},RULES) == "relative_strength"
    assert long_signal("B",BARS[:-1]+[dict(close=102,event=True)],F,F,RULES) == "event"
