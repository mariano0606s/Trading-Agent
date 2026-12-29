"""Comprobaciones sobre el motor integrado. Ejecutar desde la raíz tras quality.py."""
from dataclasses import replace
from hashlib import sha256
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import balances
from portfolio import quote
from paper_sample import inputs
from capital_risk import portfolio_veto
from paper_supervisor import Supervisor, restore
from test_cycle_veto import executor, seal, S, SHORT, T
from test_scanner import result, sample
from test_intraday import panel
from test_shorts import LOAN, ACCOUNT
from patterns import Rules
from execution_sim import execute
from test_quant import dataset, P
from quant import align, features
from research import simulate


def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("Operación admitida")


def late_conflict(path, first, other):
    e=executor(path)
    seal(e,first)
    backup=Supervisor(e).backup(path/"copy")
    assert e.prepare(first,1,T+1)["qty"]==1
    rejected(lambda:seal(e,other))
    sup=restore(backup,path/"second",e.broker,T+2)
    sup.resume(T+3,"control")
    recovered=sup.executor
    rejected(lambda:recovered.submit(first,1,T+4,T+4))
    assert not recovered.cap.snapshot()["orders"] and not e.broker.statement()["orders"]
    new=replace(first,intent="new",at=T+5)
    seal(recovered,new)
    assert recovered.prepare(new,1,T+5)["qty"]==1
    assert sup.check(T+35)=="PAPER"
    assert not recovered.cap.snapshot()["orders"]
    return dict(side=first.side,old_orders=0,new_reserved=1,expired_at_30=True)


def fees(path, signal, paid):
    e=executor(path)
    sup=Supervisor(e)
    backup=sup.backup(path/"copy")
    seal(e,signal)
    assert e.prepare(signal,4,T)["qty"]==4
    assert e.submit(signal,4,T,T,timeout=True)=="UNKNOWN"
    unit=2 if signal.side==1 else 3
    estimates={"x":100+unit,"y":3*unit}
    for ref,n in (("x",1),("y",3)):
        e.broker.event("fill",intent=signal.intent,execution=ref,qty=n,price=10000,version=1)
    e.broker.event("fee",execution=paid,cents=estimates[paid]+7)
    sup.restrict(T+1,"halt","ensayo")
    sup=restore(backup,path/"recovered",e.broker,T+2)
    assert sup.check(T+3)=="HALTED"
    book=sup.executor.cap.snapshot()
    pending="y" if paid=="x" else "x"
    assert book["accrued"]=={pending:estimates[pending]}
    assert book["positions"]["AAA"]["qty"]==4
    before=balances(book)["free"]
    assert before==1000000-40000-100-4*unit-7
    e.broker.event("fee",execution=pending,cents=estimates[pending])
    assert sup.check(T+4)=="HALTED"
    after=sup.executor.cap.snapshot()
    assert not after["accrued"] and balances(after)["free"]==before
    assert len(e.broker.statement()["orders"])==1
    return dict(side=signal.side,paid=paid,pending_cents=estimates[pending],
                free_cents=before,status="HALTED",orders=1)


def causal():
    pairs=align(dataset(),P)
    indicators=features(pairs)
    p=replace(P,commission=149.95)
    outcomes=[]
    for price in (149,150,151):
        pairs[50][0]["close"]=price
        outcomes.append(simulate(pairs,indicators,(50,51),p)[0])
    assert {o["reason"] for o in outcomes}=={"filled"}
    assert len({o["entry"] for o in outcomes})==1
    assert len({o["pnl"] for o in outcomes})==3
    return dict(closes=[149,150,151],entry=outcomes[0]["entry"],filled=3)


def rates():
    rows=panel()
    for i,rate in enumerate((.036,3.6,.072,.036),1):
        rows[i].update(open_event=False,open_borrow=LOAN|dict(asof=rows[i-1]["end"],annual_rate=rate))
    plan=dict(direction=-1,reference=100,stop=103,target=97,max_gap=1,ttl=4)
    trade,status=execute(rows,0,plan,ACCOUNT,Rules(),10000)
    assert status=="filled" and len(trade["borrow_history"])==4
    assert abs(trade["borrow"]-trade["entry"]*.01)<1e-10
    return dict(observations=4,borrow=trade["borrow"])


def supervision(path):
    e=executor(path)
    seal(e,S)
    e.prepare(S,4,T)
    e.submit(S,4,T,T)
    e.broker.event("fill",intent=S.intent,execution="f",qty=2,price=10000,version=1)
    sup=Supervisor(e)
    assert sup.check(T+1)=="PAPER"
    assert sup.marks(T+1,T+1,{"AAA":10000})=="PAPER"
    assert sup.check(T+6)=="PAPER"
    assert sup.check(T+7)=="PAUSED_ENTRIES"
    rejected(lambda:sup.resume(T+7,"sin datos"))
    assert e.protect("salida","AAA",1,T+7)=="ACKNOWLEDGED"
    assert sup.check(T+500)=="PAUSED_ENTRIES"
    b=e.cap.snapshot()
    assert b["orders"][S.intent]["qty"]==2
    peers=[quote(replace(S,symbol=k,sector=k,intent=k),1) for k in "BCDEFG"]
    groups={k:k for k in ["AAA",*"BCDEFG"]}
    orders=[b["positions"]["AAA"],b["orders"][S.intent]]
    assert portfolio_veto(b,orders+peers[:5],groups) is None
    assert portfolio_veto(b,orders+peers,groups)=="slots"
    return dict(age5="PAPER",age6="PAUSED_ENTRIES",protected=1,remaining=2,six=True,seven=False)


def calendar_change(path):
    e=executor(path)
    seal(e,S)
    e.prepare(S,1,T)
    ticket=e._stage_entry(S,1,T,T)
    _,docs=inputs([S])
    event=docs[0]|dict(id="incident",source="FED",kind="calendar",
                       event_at="2024-03-11T14:10Z",expires="2024-03-11T14:05Z")
    assert not e.update_context([event],T)
    assert e.snapshot()["tickets"][S.intent]["state"]=="SUBMITTING"
    assert e._dispatch(ticket,T,False,S)=="REJECTED"
    assert not e.broker.statement()["orders"]
    return dict(status="REJECTED",orders=0)


def main():
    if not __debug__:
        raise RuntimeError("Ejecutar sin optimizaciones")
    suite=json.loads(Path("data/quality/matrix.json").read_bytes())
    assert suite["success"] and suite["tests"]==229
    for name,expected in suite["files"].items():
        assert sha256(Path(name).read_bytes()).hexdigest()==expected,name
    evidence=json.loads(Path("evidencia_7_1.json").read_bytes())
    spec="5f2b65ac601de21e701a765d580d7a374ec78743:cierre7/contraste.py"
    src=subprocess.check_output(["git","show",spec])
    observed=subprocess.check_output([sys.executable,"-X","utf8","-"],input=src)
    assert json.loads(observed)==evidence
    assert evidence["suite"]["scenarios"]=={k:v["status"] for k,v in suite["matrix"].items()}
    runs=dict(conflicts=[],fees=[],causal=causal(),rates=rates())
    for first,other in ((S,SHORT),(SHORT,S)):
        with TemporaryDirectory() as tmp:
            runs["conflicts"].append(late_conflict(Path(tmp),first,other))
        for paid in ("x","y"):
            with TemporaryDirectory() as tmp:
                runs["fees"].append(fees(Path(tmp),first,paid))
    for test in (supervision,calendar_change):
        with TemporaryDirectory() as tmp:
            runs[test.__name__]=test(Path(tmp))
    rows=sample()
    rows[0]["symbol"]="  qQq "
    runs["renamed"]=result(rows)["reasons"]
    assert "reference" in runs["renamed"]
    print(json.dumps(runs,indent=2))


if __name__=="__main__":
    main()
