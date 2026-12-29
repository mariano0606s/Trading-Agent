"""Medición local de la recuperación con una orden parcial y parada confirmada."""
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from paper_broker import PaperBroker
from paper_execution import Executor
from paper_sample import inputs
from paper_supervisor import Supervisor,restore
from portfolio import Signal
from reservations import Capital


def trial(folder):
    t=1710165600
    signal=Signal("a","AAA","tech","P-L",10000,9700,100,t,t+300)
    broker=PaperBroker(folder/"market",1000000)
    cap=Capital(folder/"book",1000000,"CASH",{"AAA":"a"})
    e=Executor(cap,broker,["P-L"],t)
    sup=Supervisor(e)
    backup=sup.backup(folder/"copy")
    e.seal_cycle([signal],*inputs([signal]),t)
    e.prepare(signal,5,t)
    e.submit(signal,5,t,t)
    broker.event("fill",intent="a",execution="f1",qty=2,price=9900,version=1)
    broker.event("fee",execution="f1",cents=50)
    sup.restrict(t+1,"halt","ensayo")
    start=perf_counter()
    recovered=restore(backup,folder/"restored",broker,t+2)
    elapsed=perf_counter()-start
    state=recovered.executor.cap.snapshot()
    p=state["paper"]
    statement=broker.statement()
    if (not p["halt"] or p["recovery"] or p["executions"]!=statement["executions"]
            or p["charges"]!=statement["charges"] or state["settled"]!=980150
            or state["positions"]["AAA"]["qty"]!=2 or state["orders"]["a"]["qty"]!=3
            or len(statement["orders"])!=1):
        raise RuntimeError("Recuperación incompleta")
    return elapsed*1000


if __name__=="__main__":
    times=[]
    for _ in range(10):
        with TemporaryDirectory() as tmp:
            times.append(trial(Path(tmp)))
    print(f"n={len(times)} mediana={median(times):.1f} ms máximo={max(times):.1f} ms")
    print("Sin diferencias en ejecuciones ni comisiones. Parada conservada.")
