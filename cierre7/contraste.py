"""Pruebas de cierre en bases temporales. No modifica el motor ni los datos del usuario."""
from dataclasses import replace
import gc
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from lab import Protocol, generate, load, run
from ledger import balances
from paper_broker import PaperBroker
from paper_execution import Executor
from paper_sample import inputs
from paper_supervisor import Supervisor, restore
from quant import features
from reconcile import reconcile
from research import research
from reservations import Capital
from test_paper_execution import desk, S, T
from test_reconcile import start
from test_scanner import sample, result


def attempt(fn):
    try:
        return fn()
    except ValueError as exc:
        return str(exc)


def conflict(path):
    # Ambas estrategias tienen permiso y el préstamo está vigente.
    cap=Capital(path/"book",1000000,"BORROW_SIM",{"AAA":"a"})
    e=Executor(cap,PaperBroker(path/"broker",1000000),["P-L","P-S"],T)
    short=replace(S,intent="b",strategy="P-S",stop=10200,borrow=5,borrow_until=T+60,loan_cost=1)
    rows,docs=inputs([S])
    e.seal_cycle([S],rows,docs,T)
    second=attempt(lambda:e.seal_cycle([short],rows,docs,T))
    first=attempt(lambda:e.prepare(S,1,T)["qty"])
    status=attempt(lambda:e.submit(S,1,T+1,T+1))
    return dict(second=second,first=first,status=status,orders=len(e.broker.statement()["orders"]))


def reopened(path):
    e=desk(path,False)
    short=replace(S,intent="b",strategy="P-S",stop=10200,borrow=5,borrow_until=T+60,loan_cost=1)
    rows,docs=inputs([S])
    e.seal_cycle([S,short],rows,docs,T)
    before=e.prepare(S,1,T)
    update=e.update_context([{}],T)
    reconciled=reconcile(e,T)
    attempt(lambda:e.seal_cycle([S],rows,docs,T))
    qty=attempt(lambda:e.prepare(S,1,T)["qty"])
    status=attempt(lambda:e.submit(S,1,T+1,T+1))
    return dict(before=before,update=update,reconciled=reconciled,qty=qty,status=status)


def invalid_calendar(path):
    e=desk(path)
    e.prepare(S,1,T)
    newer=replace(S,at=T+1,intent="next")
    rows,docs=inputs([newer])
    docs.append(docs[0]|dict(id="fed",source="FED",kind="calendar",
                             event_at="2024-03-11T14:10Z",expires="2024-03-11T14:05Z"))
    notice=attempt(lambda:e.seal_cycle([newer],rows,docs,T+1))
    status=attempt(lambda:e.submit(S,1,T+2,T+2))
    return dict(notice=notice,status=status,alerts=e.snapshot()["alerts"])


def commissions(path):
    e=start(path)
    for ref,qty in [("x",2),("y",3)]:
        e.broker.event("fill",intent="a",execution=ref,qty=qty,price=10000,version=1)
    out=[]
    for ref,fee in [("x",110),("y",6)]:
        e.broker.event("fee",execution=ref,cents=fee)
        if not reconcile(e,T+2):
            raise RuntimeError("Conciliación fallida")
        bal=balances(e.cap.snapshot())
        out.append(dict(confirmed=ref,accrued=bal["accrued"],free=bal["free"]))
    return out


def reuse(path):
    source=path/"sample.csv"
    cutoff=generate(source)
    p=Protocol("SIM","SPY_SIM")
    report=run(source,path,"control",cutoff,p,True)
    m=json.loads(report.read_bytes())["manifest"]
    _,pairs=load(source,path,"control",cutoff,p)
    # La longitud es correcta, pero el tramo desplazado incluye las 40 sesiones finales.
    shifted=pairs[40:]
    db=path/"lab.sqlite"
    trial=attempt(lambda:research(db,m,shifted,features(shifted),replace(p,threshold=.001)))
    with sqlite3.connect(db) as c:
        row=c.execute("SELECT state FROM trials WHERE id=?",(trial,)).fetchone()
    return dict(trial=trial,state=row[0] if row else None,
                overlap=len(set(m["sessions"][160:]) & {str(x["session"]) for x,_ in shifted}))


def recovery(path):
    e=desk(path)
    sup=Supervisor(e)
    backup=sup.backup(path/"copy")
    e.prepare(S,5,T)
    e.submit(S,5,T,T,timeout=True)
    e.broker.event("fill",intent="a",execution="f",qty=2,price=9900,version=1)
    sup.restrict(T+1,"halt","incidente")
    out=[]
    for i in (1,2):
        restored=restore(backup,path/f"new{i}",e.broker,T+2*i)
        status=restored.check(T+2*i+1)
        b=restored.executor.cap.snapshot()
        out.append(dict(status=status,position=b["positions"]["AAA"]["qty"],
                        reserved=b["orders"]["a"]["qty"],orders=len(e.broker.statement()["orders"])))
    return out


def main():
    results={}
    for test in (recovery,conflict,reopened,commissions,reuse,invalid_calendar):
        with TemporaryDirectory() as tmp:
            results[test.__name__]=test(Path(tmp))
            gc.collect()  # Liberar conexiones SQLite antes de retirar la carpeta en Windows.
    results["scanner"]={s:result([r|dict(symbol=s) for r in sample()])["accepted"]
                        for s in ("SPY","spy","SPY ")}
    matrix=json.loads(Path("data/quality/matrix.json").read_bytes())
    results["suite"]=dict(tests=matrix["tests"],success=matrix["success"],
        scenarios={k:v["status"] for k,v in matrix["matrix"].items()})
    print(json.dumps(results,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
