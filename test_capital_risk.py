from dataclasses import replace
import pytest
from ledger import new_book,enter,flow
from capital_risk import clusters,monitor,portfolio_veto,veto,fit
from portfolio import quote
from test_portfolio import S,SHORT


def test_t06():
    b = new_book(1000000)
    assert veto(b,SHORT,10,1000,{"AAA":"a"}) == "no_short_permission"
    b["profile"]="BORROW_SIM"
    assert veto(b,SHORT,10,1100,{"AAA":"a"}) == "borrow"
    assert veto(b,SHORT,10,1000,{"AAA":"a"}) is None
    assert veto(b,S,16,1000,{"AAA":"a"}) == "entry_risk"
    assert veto(b,S,11,1000,{"AAA":"a"}) == "symbol_limit"


@pytest.mark.parametrize("loss,state",[(9999,"NORMAL"),(10000,"PAUSED"),(50000,"REDUCE_ONLY"),(80000,"HALTED")])
def test_t19(loss,state):
    b = new_book(1000000)
    enter(b,quote(replace(S,fixed=0,variable=0),10))
    b["positions"]["AAA"]["mark"] -= loss//10
    assert monitor(b)==state
    flow(b,200000)
    b["positions"]["AAA"]["mark"]=10000
    assert monitor(b)==state


def test_weekly_pause():
    b = new_book(1000000)
    b.update(week="50/49")
    assert monitor(b)=="PAUSED"


def test_clusters_and_sector():
    b = new_book(1000000)
    group = clusters({s:list(range(20)) for s in ("AAA","B","C")})
    for name in ("B","C"):
        b["orders"][name] = quote(replace(S,symbol=name),10)
    assert fit(b,S,10,1000,{k:k for k in group}) == (5,"sector")
    assert veto(b,S,1,1000,group) == "correlation"
    assert veto(b,S,1,1000,{}) == "missing_correlation"


def test_t23_t28():
    b = new_book(1000000)
    for name in "BCDE":
        b["orders"][name] = quote(replace(S,symbol=name,sector=name),10)
    groups = {x:x for x in ("AAA","B","C","D","E","F","G")}
    assert veto(b,S,10,1000,groups) == "stress"
    assert fit(b,S,10,1000,groups) == (9,"stress")
    assert portfolio_veto(b,[quote(replace(S,symbol=k),1) for k in groups],groups)=="slots"
    for o in b["orders"].values():
        o["stop"]=9520
    assert veto(b,S,10,1000,groups)=="open_risk"
