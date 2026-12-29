import pytest
from regime import classify, permits
from execution_sim import execute, exit_price
from patterns import Rules
from test_intraday import panel
from test_shorts import LOAN,ACCOUNT


def test_filter():
    b = panel()[0]
    f = dict(market=.004,sector=.002)
    assert classify(b|{"breadth":.7},f,Rules()) == "BULL"
    assert classify(b|{"vix":35},f,Rules()) == "STRESS"
    assert not permits("STRESS","B-L",False)
    assert not permits("EVENT","P-S",True)
    assert permits("BEAR","B-L",False) and not permits("BEAR","B-L",True)
    assert permits("RANGE","M-S",True) and permits("COMPRESSION","B-L",True)


@pytest.mark.parametrize("side",[1,-1])
def test_t15(side):
    p = dict(direction=side,stop=100-side,target=100+side)
    both = dict(open=100,low=95,high=105)
    assert exit_price(both,p) == (100-side,"stop")
    assert exit_price(both|{"open":100-3*side},p) == (100-3*side,"gap_stop")


def test_recheck_and_recall():
    rows = panel()
    for r in rows:
        r["open_event"] = False
    order = dict(direction=-1,reference=100,stop=103,target=97,max_gap=1,ttl=4)
    def run():
        return execute(rows,0,order,ACCOUNT,Rules(),10000)
    assert run()[1] == "not_shortable"
    rows[1]["open_borrow"] = LOAN|{"asof":rows[0]["end"]}
    trade = run()[0]
    assert trade["reason"] == "forced_cover"
    assert trade["pnl"] == pytest.approx(trade["gross"]-trade["friction"]-trade["fees"]-trade["borrow"])
    rows[1]["open"] = 102
    assert run()[1] == "expired"
