from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import pytest
from paper_broker import PaperBroker
from paper_execution import Executor
from paper_sample import inputs
from paper_supervisor import Supervisor,restore
from reconcile import reconcile
from reservations import Capital
from test_paper_execution import S,T

SHORT=replace(S,intent="b",strategy="P-S",stop=10200,borrow=5,borrow_until=T+60,loan_cost=1)


def executor(path):
    cap=Capital(path/"book",1000000,"BORROW_SIM",{"AAA":"a"})
    return Executor(cap,PaperBroker(path/"broker",1000000),["P-L","P-S"],T)


def seal(e,*signals):
    return e.seal_cycle(signals,*inputs(signals),signals[0].at)


def blocked(e,at):
    assert e.prepare(S,1,at)["qty"]==0
    with pytest.raises(ValueError):
        e.submit(S,1,at,at)
    assert not e.cap.snapshot()["orders"]
    assert not e.broker.statement()["orders"]


@pytest.mark.parametrize("reserved",[False,True])
def test_a02_separate(tmp_path,reserved):
    e=executor(tmp_path)
    seal(e,S)
    if reserved:
        assert e.prepare(S,1,T+1)["qty"]==1
    with pytest.raises(ValueError):
        seal(e,SHORT)
    blocked(e,T+1)


def test_a02_reopened(tmp_path):
    e=executor(tmp_path)
    backup=Supervisor(e).backup(tmp_path/"backup")
    seal(e,S,SHORT)
    assert e.prepare(S,1,T)["reason"]=="conflict"
    assert not e.update_context([{}],T)
    assert reconcile(e,T)
    with pytest.raises(ValueError):
        seal(e,S)
    blocked(e,T)
    e=Executor(e.cap,e.broker,e.approved,T)
    assert reconcile(e,T)
    blocked(e,T)
    sup=restore(backup,tmp_path/"restored",e.broker,T+1)
    sup.resume(T+1,"revisión simulada")
    with pytest.raises(ValueError):
        seal(sup.executor,S)
    blocked(sup.executor,T+1)
    fresh=replace(S,at=T+2,intent="fresh")
    seal(sup.executor,fresh)
    assert sup.executor.prepare(fresh,1,T+2)["qty"]==1


def test_idempotent(tmp_path):
    e=executor(tmp_path)
    key=seal(e,S)
    e.prepare(S,1,T)
    assert seal(e,S)==key
    assert e.submit(S,1,T,T)=="ACKNOWLEDGED"


def test_concurrent_seals(tmp_path):
    e=executor(tmp_path)
    def submit(s):
        try:
            return seal(e,s)
        except ValueError:
            return None
    with ThreadPoolExecutor(2) as pool:
        assert sum(bool(x) for x in pool.map(submit,[S,SHORT]))==1
    blocked(e,T)
    assert e.prepare(SHORT,1,T)["qty"]==0


def test_staged_veto(tmp_path):
    e=executor(tmp_path)
    seal(e,S)
    e.prepare(S,1,T)
    ticket=e._stage_entry(S,1,T,T)
    with pytest.raises(ValueError):
        seal(e,SHORT)
    assert e.cap.snapshot()["orders"]["a"]["qty"]==1
    assert e._dispatch(ticket,T,False,S)=="REJECTED"
    assert not e.broker.statement()["orders"]
