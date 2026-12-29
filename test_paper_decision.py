from contextlib import closing
from dataclasses import replace
import sqlite3
import pytest

from market import utc
from paper_sample import inputs
from paper_supervisor import Supervisor,restore
from test_paper_broker import FILL
from test_paper_execution import S,T,desk
from test_scanner import sample,result


def rejected(e,s,reason):
    assert e.prepare(s,1,s.at)==dict(qty=0,reason=reason)
    with pytest.raises(ValueError):
        e.submit(s,1,s.at,s.at)
    assert not e.cap.snapshot()["orders"] and not e.broker.statement()["orders"]
    with closing(sqlite3.connect(e.cap.path)) as db:
        assert reason in db.execute("SELECT detail FROM events WHERE action='reject' ORDER BY seq DESC").fetchone()[0]


def test_r10_reference():
    assert "reference" in result([r|dict(symbol="SPY") for r in sample()])["reasons"]


@pytest.mark.parametrize("case",["missing_cycle","calendar:missing_calendar","ineligible","conflict","signal_changed"])
def test_r15_r20(tmp_path,case):
    e=desk(tmp_path,False)
    rows,docs=inputs([S])
    signals=[S]
    if case=="conflict":
        signals.append(replace(S,intent="short",strategy="P-S",stop=10100,loan_cost=1))
    if case!="missing_cycle":
        e.seal_cycle(signals,[] if case=="ineligible" else rows,[] if case.startswith("calendar") else docs,T)
    rejected(e,replace(S,price=10001) if case=="signal_changed" else S,case)
    with pytest.raises(ValueError):
        e.cap.reserve(S,T,exact=1)
    if case=="conflict":
        with pytest.raises(ValueError):
            e.seal_cycle([S],rows,docs,T)


@pytest.mark.parametrize("stamp",["2024-03-16T00:00Z","2024-03-16T15:00Z","2024-07-04T15:00Z",
                                  "2024-11-29T18:00Z","2024-03-12T13:29Z"])
def test_r17(tmp_path,stamp):
    e=desk(tmp_path,False)
    t=int(utc(stamp).timestamp())
    signal=replace(S,at=t,expires=t+30)
    e.seal_cycle([signal],[],[],t)
    rejected(e,signal,"market_closed")


@pytest.mark.parametrize("case",["coverage","early_close","calendar"])
def test_refresh_at_submit(tmp_path,case):
    e=desk(tmp_path,False)
    t=int(utc("2024-11-29T17:59:59Z").timestamp()) if case=="early_close" else T
    s=replace(S,at=t,expires=t+30)
    rows,docs=inputs([s])
    if case=="coverage":
        docs[0]["expires"]="2024-03-11T14:00:01Z"
    if case=="calendar":
        docs.append(docs[0]|dict(id="fed",source="FED",kind="calendar",
                    event_at="2024-03-11T14:30:01Z",expires="2024-03-11T16:00Z"))
    e.seal_cycle([s],rows,docs,t)
    assert e.prepare(s,1,t)["qty"]==1
    with pytest.raises(ValueError,match="calendar|market_closed"):
        e.submit(s,1,t+1,t+1)
    assert not e.broker.statement()["orders"]
    Supervisor(e).check(t+31)
    assert not e.cap.snapshot()["orders"]


def test_r21(tmp_path):
    e=desk(tmp_path)
    e.prepare(S,5,T)
    e.submit(S,5,T,T)
    e.broker.event("fill",**FILL)
    sup=Supervisor(e)
    sup.check(T+1)
    assert sup.marks(T+1,T+1,{"AAA":9900})=="PAPER"
    assert sup.check(T+6)=="PAPER"
    assert sup.check(T+601)=="PAUSED_ENTRIES"
    assert e.snapshot()["alerts"][-1]["reason"]=="stale_marks"
    assert e.protect("exit","AAA",1,T+602)=="ACKNOWLEDGED"


def test_partial_disconnect_halt_restore(tmp_path):
    e=desk(tmp_path)
    sup=Supervisor(e)
    backup=sup.backup(tmp_path/"copy")
    order=e.prepare(S,5,T)
    e.submit(S,5,T,T,timeout=True)
    e.broker.event("fill",**FILL)
    e.broker.connected=False
    sup.restrict(T+1,"halt","pérdida de enlace")
    assert sup.check(T+40)=="HALTED"
    assert e.cap.snapshot()["orders"]["a"]["qty"]==5
    e.broker.connected=True
    recovered=restore(backup,tmp_path/"restored.db",e.broker,T+41)
    assert recovered.check(T+42)=="HALTED"
    b=recovered.executor.cap.snapshot()
    assert b["positions"]["AAA"]["qty"]==2 and b["orders"]["a"]["qty"]==3
    assert e.broker.statement()["orders"]["a"]["ticket"]["decision"]==order["decision"]
    assert len(e.broker.statement()["orders"])==1


@pytest.mark.parametrize("profile",["CASH","BORROW_SIM"])
@pytest.mark.parametrize("variant",["P-L","P-S","B-L","B-S","M-L","M-S"])
def test_variant_trace(tmp_path,profile,variant):
    from reservations import Capital
    from paper_broker import PaperBroker
    from paper_execution import Executor
    cap=Capital(tmp_path/"book",1000000,profile,{"AAA":"a"})
    e=Executor(cap,PaperBroker(tmp_path/"sim",1000000),[variant],T)
    short=variant.endswith("-S")
    s=replace(S,strategy=variant,stop=10200 if short else 9700,
              borrow=10,borrow_until=T+300,loan_cost=2)
    trace=e.seal_cycle([s],*inputs([s]),T)
    if short and profile=="CASH":
        rejected(e,s,"no_short_permission")
        return
    assert e.prepare(s,2,T)["decision"]==trace
    assert e.submit(s,2,T,T)=="ACKNOWLEDGED"
    e.broker.event("fill",**(FILL|dict(price=s.price)))
    assert Supervisor(e).check(T+1)=="PAPER"
    assert e.snapshot()["tickets"]["a"]["ticket"]["decision"]==trace
    assert cap.snapshot()["positions"]["AAA"]["side"]==s.side


@pytest.mark.parametrize("bad",[True,False])
def test_new_information(tmp_path,bad):
    e=desk(tmp_path)
    e.prepare(S,1,T)
    t="2024-03-11T14:00:01Z"
    doc=inputs([S])[1][0]|dict(id="fed",source="FED",kind="calendar",available=t,
                                event_at=t,expires="2024-03-11T14:01Z" if bad else "2024-03-11T15:00Z")
    assert e.update_context([doc],T+1) is not bad
    with pytest.raises(ValueError):
        e.submit(S,1,T+1,T+1)
    assert not e.broker.statement()["orders"]
