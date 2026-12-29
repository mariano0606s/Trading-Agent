import pytest
from market import utc
from shorts import short_signal, borrow_reason, borrow_cost
from patterns import plan, Rules

TIME = "2024-03-04T17:00Z"
LOAN = dict(asof=TIME,eligible=True,recall=False,shares=1,annual_rate=.036)
ACCOUNT = "BORROW_SIM"


@pytest.mark.parametrize("change", [dict(eligible=False),dict(shares=0),dict(recall=True),
    dict(annual_rate=None),dict(asof="2024-03-04T17:01Z"),dict(asof="2024-03-04T16:44Z")])
def test_veto(change):
    assert borrow_reason(LOAN|change,utc(TIME),ACCOUNT)
    assert borrow_reason(LOAN,utc(TIME),"CASH")
    assert borrow_cost(100,LOAN) == pytest.approx(.01)


@pytest.mark.parametrize("name", ["P","B","M"])
def test_short(name):
    bars = [dict(close=100,volume=200),dict(close=101,volume=100,high=102,low=99),
            dict(close=98,event=False,end=TIME,borrow=LOAN)]
    f = dict(ema=100,slope=-.1,hour=-.01,atr=1,mean=96,low=99,rs=-.01,sector_rs=-.01,rvol=2)
    assert short_signal(name,bars,f,{"z":2.1},Rules(),ACCOUNT) == "signal"
    assert short_signal(name,bars,f,{"z":2.1},Rules(),"CASH") == "cash_or_no_permission"
    p = plan(name,-1,*bars[1:],f,Rules())
    assert p["target"] < 98 < p["stop"]
