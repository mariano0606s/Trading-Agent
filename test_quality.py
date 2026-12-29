import pytest
from intraday import contexts
from ledger import balances
from market_intelligence import Intelligence
from paper_supervisor import Supervisor
from reconcile import reconcile
from test_intel_feed import DOC,LATER
from test_intraday import panel
from test_paper_broker import FILL
from test_paper_execution import desk,S,T
from test_reconcile import start


def test_r06(tmp_path,monkeypatch):
    e=desk(tmp_path)
    e.prepare(S,5,T)
    def unavailable(*args,**kwargs):
        raise TimeoutError()
    monkeypatch.setattr(e.broker,"submit",unavailable)
    assert e.submit(S,5,T,T)=="UNKNOWN"
    assert not reconcile(e,T+500)
    assert balances(e.cap.snapshot())["reserved"]==50110


def test_r14():
    invalid=DOC|dict(text="Revenue: 42 USD\nRevenue: 43 USD")
    assert Intelligence([invalid]).context("SIM",LATER)["news"]


def test_r16():
    rows=panel()
    rows[70]["available"]=rows[71]["end"]
    with pytest.raises(ValueError):
        contexts(rows)


def test_r19(tmp_path):
    e=start(tmp_path)
    e.broker.event("fill",**FILL)
    for fee in (40,40,55):
        e.broker.event("fee",execution="f1",cents=fee)
        assert reconcile(e,T+2)
        assert e.cap.snapshot()["settled"]==1000000-2*9900-fee


def test_watch(tmp_path):
    e=desk(tmp_path)
    sup=Supervisor(e)
    sup.heartbeat(T)
    assert sup.check(T+5)=="PAPER"
    assert e.prepare(S,1,T+6)["reason"]=="heartbeat_lost"
    assert sup.check(T+6)=="PAUSED_ENTRIES"
    with pytest.raises(ValueError):
        sup.resume(T+7,"revisado")
    sup.heartbeat(T+8)
    assert sup.check(T+8)=="PAUSED_ENTRIES"
    sup.resume(T+8,"verificado")
    assert sup.check(T+8)=="PAPER"
    assert len([a for a in e.snapshot()["alerts"] if a["reason"]=="heartbeat_lost"])==1
    sup.heartbeat(T+20)
    assert sup.check(T+20)=="PAUSED_ENTRIES"


def test_status(tmp_path):
    from paper_status import status
    e=start(tmp_path,True)
    before=e.cap.snapshot()
    report=status(e.cap.path)
    assert report["recovery"] and report["tickets"]["a"]=="UNKNOWN"
    assert report["balances"]["reserved"]==50110
    assert e.cap.snapshot()==before
