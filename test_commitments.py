from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import pytest
from capital_risk import portfolio_veto
from execution_sim import execute
from ledger import balances,new_book
from paper_supervisor import Supervisor
from patterns import Rules
from portfolio import quote
from reconcile import reconcile
from test_intraday import panel
from test_paper_broker import FILL
from test_paper_execution import S,T,desk
from test_reconcile import start
from test_shorts import LOAN,ACCOUNT


def test_r04(tmp_path):
    e=start(tmp_path)
    e.broker.event("fill",**(FILL|dict(qty=5,price=10000)))
    for fee,expected in [(None,110),(110,110),(80,80),(0,0)]:
        if fee is not None:
            e.broker.event("fee",execution="f1",cents=fee)
        assert reconcile(e,T+2)
        b=balances(e.cap.snapshot())
        assert b["free"]==950000-expected
        assert b["nav"]==1000000-expected
        assert b["accrued"]==(110 if fee is None else 0)


def test_r05():
    groups={k:k for k in "ABCDEFG"}
    orders=[quote(replace(S,symbol=k,sector=k),1) for k in "ABCDEF"]
    b=new_book(1000000)
    assert portfolio_veto(b,orders+[orders[0]],groups) is None
    assert portfolio_veto(b,orders+[quote(replace(S,symbol="G"),1)],groups)=="slots"
    assert portfolio_veto(b,orders+[quote(replace(S,symbol="A"),10)],groups)=="symbol_limit"


def test_r09():
    rows=panel()
    for i,r in enumerate(rows[1:5],1):
        r.update(open_event=False,open_borrow=LOAN|{"asof":rows[i-1]["end"]})
    order=dict(direction=-1,reference=100,stop=103,target=97,max_gap=1,ttl=4)
    def run():
        return execute(rows,0,order,ACCOUNT,Rules(),10000)[0]
    trade=run()
    rows[2]["open_borrow"]["annual_rate"]=3.6
    shock=run()
    assert shock["borrow"]==pytest.approx(trade["borrow"]*100)
    assert trade["pnl"]-shock["pnl"]==pytest.approx(shock["borrow"]-trade["borrow"])


@pytest.mark.parametrize("state",["unsent","unknown","pending","submitting"])
def test_r18(tmp_path,state,monkeypatch):
    e=desk(tmp_path)
    e.prepare(S,5,T)
    if state=="submitting":
        monkeypatch.setattr(e,"_dispatch",lambda *args:None)
    if state!="unsent":
        e.submit(S,5,T,T,timeout=state=="unknown")
    if state=="pending":
        e.cancel("a",T+1)
    if state=="unknown":
        e.broker.connected=False
    Supervisor(e).check(T+500)
    assert balances(e.cap.snapshot())["reserved"]==(0 if state=="unsent" else 50110)


def test_two_writers(tmp_path):
    e=desk(tmp_path)
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(lambda _:e.prepare(S,5,T),range(2)))
    assert sorted(r["qty"] for r in results)==[0,5]
    assert balances(e.cap.snapshot())["reserved"]==50110


@pytest.mark.parametrize("side",[1,-1])
@pytest.mark.parametrize("partial",[1,2,3])
def test_sequence(tmp_path,side,partial):
    from paper_broker import PaperBroker
    from paper_execution import Executor
    from paper_sample import inputs
    from reservations import Capital
    cap=Capital(tmp_path/"book",1000000,"BORROW_SIM",{"AAA":"a"})
    market=PaperBroker(tmp_path/"sim",1000000)
    s=replace(S,strategy="P-S",stop=10100,borrow=10,borrow_until=T+300,loan_cost=1) if side<0 else S
    e=Executor(cap,market,[s.strategy],T)
    e.seal_cycle([s],*inputs([s]),T)
    order=e.prepare(s,4,T)
    e.submit(s,4,T,T)
    for ref,qty in [("x",partial),("y",4-partial)]:
        market.event("fill",intent="a",execution=ref,qty=qty,price=10000,version=1)
        assert reconcile(e,T+1)
        b=balances(cap.snapshot())
        assert b["accrued"]+b["reserved"]==order["fees"]+(4-partial if ref=="x" else 0)*10000
    market.event("fee",execution="x",cents=50)
    dividend=dict(id="d1",symbol="AAA",cents=10)
    assert market.event("dividend",**dividend)
    assert reconcile(e,T+2)
    unpaid=(4-partial)*(3 if side<0 else 2)
    assert cap.snapshot()["accrued"]=={"y":unpaid}
    assert balances(cap.snapshot())["nav"]==1000000+side*40-50-unpaid
    for k in ("u","v"):
        assert e.protect(k,"AAA",2,T+3)=="ACKNOWLEDGED"
        assert reconcile(e,T+3)
    for k in ("v","u"):
        market.event("fill",intent=k,execution=k,qty=2,price=10000-side*10,version=1)
        market.event("settle",execution=k)
    assert not market.event("dividend",**dividend)
    market.event("fee",execution="y",cents=60)
    assert reconcile(e,T+4)
    b=balances(cap.snapshot())
    assert b["free"]==b["nav"]==market.statement()["cash"]==1000000+side*40-40-110
    assert not any(b[k] for k in ("pending","reserved","gross","accrued"))


def test_fee_changes_cash_floor(tmp_path):
    from capital_risk import veto
    e=start(tmp_path)
    e.broker.event("fill",**(FILL|dict(qty=5,price=10000)))
    assert reconcile(e,T+2)
    book=e.cap.snapshot()
    # Efectivo ya comprometido en liquidaciones pendientes.
    book["settled"]-=739850
    book["pending"]["sale"]=739850
    s=replace(S,intent="b",symbol="BBB")
    assert veto(book,s,1,T+2,e.cap.groups)=="cash_floor"
    book["accrued"].clear()
    assert veto(book,s,1,T+2,e.cap.groups) is None


@pytest.mark.parametrize("first,fee,unpaid,estimate",[("x",110,"y",6),("y",15,"x",104)])
def test_a04_separate_fees(tmp_path,first,fee,unpaid,estimate):
    from capital_risk import veto
    e=start(tmp_path)
    for ref,n in [("x",2),("y",3)]:
        e.broker.event("fill",intent="a",execution=ref,qty=n,price=10000,version=1)
    for amount in (fee,0,fee):
        e.broker.event("fee",execution=first,cents=amount)
        assert reconcile(e,T+2)
        b=e.cap.snapshot()
        assert b["accrued"]=={unpaid:estimate}
        assert balances(b)["free"]==950000-amount-estimate
    if first=="x":
        b["settled"]-=739807
        b["pending"]["sale"]=739807
        other=replace(S,intent="c",symbol="BBB")
        assert veto(b,other,1,T+2,e.cap.groups)=="cash_floor"
        b["accrued"].clear()
        assert veto(b,other,1,T+2,e.cap.groups) is None
    before=balances(e.cap.snapshot())
    e.broker.event("fee",execution=unpaid,cents=estimate)
    assert reconcile(e,T+3)
    after=balances(e.cap.snapshot())
    assert after["free"]==before["free"] and after["accrued"]==0
