"""Casos de auditoría. Ejecutar desde la raíz con python -m auditoria.comprobar."""
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from capital import example
from capital_risk import veto
from intel_demo import documents
from intel_experiment import experiment
from intel_feed import Feed
from intraday import contexts
from lab import generate,run as lab_run
from ledger import balances,new_book
from market import utc
from market_intelligence import Intelligence
from paper_broker import PaperBroker
from paper_execution import Executor
from paper_supervisor import Supervisor,restore
from portfolio import resolve
from protocol import Protocol
from quant import align,features
from reconcile import reconcile
from reservations import Capital
from research import simulate
from strategy_demo import sample as intraday_sample
from test_intel_feed import DOC,COVER,LATER
from test_paper_broker import FILL
from test_paper_execution import desk
from test_portfolio import S,SHORT
from test_quant import dataset,P
from test_reconcile import start
from test_scanner import result,sample
from test_shorts import ACCOUNT,LOAN
from execution_sim import execute


def probe(root):
    observations = {}
    def record(key,expected,actual):
        observations[key] = {"esperado":expected,"observado":actual,"cumple":actual==expected}

    def folder(name):
        d = root/name
        d.mkdir()
        return d

    # Restauración desde una copia anterior a una orden de parada.
    path=folder("halt")
    e=desk(path)
    sup=Supervisor(e)
    backup=sup.backup(path/"backup")
    sup.restrict(1001,"halt","prueba local")
    recovered=restore(backup,path/"new.db",e.broker,1002)
    status=recovered.check(1003)
    try:
        qty=recovered.executor.prepare(S,1,1004)["qty"]
    except ValueError:
        qty=0
    record("R01",["HALTED",0],[status,qty])

    # Una orden nueva tras la copia debe quedar bloqueada hasta que se resuelva.
    path=folder("unseen")
    e=desk(path)
    backup=Supervisor(e).backup(path/"backup")
    e.prepare(S,5,1000)
    e.submit(S,5,1001,1001)
    e.broker.event("fill",**FILL)
    recovered=restore(backup,path/"new.db",e.broker,1002)
    record("R02","RECOVERY",recovered.check(1003))
    record("R03",2,recovered.executor.cap.snapshot()["positions"].get("AAA",{}).get("qty",0))

    # Comisión notificada después del llenado.
    e=start(folder("fees"))
    e.broker.event("fill",**(FILL|{"qty":5,"price":10000}))
    assert reconcile(e,1002)
    before=balances(e.cap.snapshot())["free"]
    e.broker.event("fee",execution="f1",cents=110)
    assert reconcile(e,1003)
    after=balances(e.cap.snapshot())["free"]
    record("R04",after,before)

    # Un parcial con remanente representa solo una posición económica.
    e=start(folder("partial"))
    e.broker.event("fill",**FILL)
    assert reconcile(e,1002)
    b=e.cap.snapshot()
    # Crear cuatro reservas mínimas de símbolos distintos para probar la sexta plaza.
    from portfolio import quote
    for name in "BCDE":
        b["orders"][name]=quote(replace(S,intent=name,symbol=name),1)
    groups={k:k for k in ("AAA","B","C","D","E","F")}
    record("R05",None,veto(b,replace(S,symbol="F",intent="f"),1,1003,groups))

    # Pérdida de referencia a un envío antes de que el mercado lo vea.
    e=desk(folder("uncertain"))
    e.prepare(S,5,1000)
    def unavailable(*args,**kwargs):
        raise TimeoutError()
    e.broker.submit=unavailable
    assert e.submit(S,5,1001,1001)=="UNKNOWN"
    record("R06",[False,50110],[reconcile(e,1002),balances(e.cap.snapshot())["reserved"]])

    # Riesgo con préstamo sin importe disponible, cuenta Cash y perfil de cortos.
    record("R07","no_short_permission",veto(new_book(1000000),SHORT,1,1001,{"AAA":"a"}))
    record("R08","borrow",veto(new_book(1000000,ACCOUNT),SHORT,1,1100,{"AAA":"a"}))

    # Cambio de tarifa a la apertura siguiente de una posición ya viva.
    from test_intraday import panel
    rows=panel()
    for i,r in enumerate(rows[1:5],1):
        r.update(open_event=False,open_borrow=LOAN|{"asof":rows[i-1]["end"]})
    order=dict(direction=-1,reference=100,stop=103,target=97,max_gap=1,ttl=4)
    from patterns import Rules
    trade=execute(rows,0,order,ACCOUNT,Rules(),10000)[0]
    rows[2]["open_borrow"]["annual_rate"]=3.6
    shock=execute(rows,0,order,ACCOUNT,Rules(),10000)[0]
    record("R09",True,shock["borrow"]>trade["borrow"] or shock["reason"]=="forced_cover")

    # Comprobar si la elegibilidad del universo se aplica antes del ranking.
    record("R10",False,result([r|{"symbol":"SPY"} for r in sample()])["accepted"])

    # Acortar una sesión conserva 39 sesiones de la reserva original.
    path=folder("holdout")
    raw=path/"original.csv"
    cutoff=generate(raw)
    p=Protocol("SIM","SPY_SIM")
    full=lab_run(raw,path,"control",cutoff,p,True)
    df=pl.read_csv(raw)
    shorter=path/"corto.csv"
    df.head(df.height-2).write_csv(shorter)
    def sessions(file):
        m=json.loads(file.read_bytes())["manifest"]
        return set(m["sessions"][m["windows"]["final"][0]:])
    try:
        second=lab_run(shorter,path,"control",cutoff,replace(p,threshold=.001),True)
        overlap=len(sessions(full)&sessions(second))
    except ValueError as exc:
        if "ya abierto" not in str(exc):
            raise
        overlap=0
    record("R11",0,overlap)

    # Únicamente cambia el cierre futuro. Comisión alta permitida por el contrato.
    pairs=align(dataset(),P)
    f=features(pairs)
    p=replace(P,commission=149.95)
    a=simulate(pairs,f,(50,51),p)[0]["reason"]
    pairs[50][0]["close"]=151
    b=simulate(pairs,f,(50,51),p)[0]["reason"]
    record("R12",a,b)

    # Datos sintéticos y configuración de modelo externo.
    scheduled=DOC|dict(id="agenda",kind="calendar",source="ISSUER",event_at="2024-03-11T15:45Z",
                       expires="2024-03-11T15:30Z")
    record("R13",True,bool(Feed([scheduled,COVER]).calendar("SIM",scheduled["event_at"])))
    invalid=DOC|dict(text="Revenue: 42 USD\nRevenue: 43 USD")
    record("R14",True,bool(Intelligence([invalid]).context("SIM",LATER)["news"]))

    # Igual instante de la señal que alimenta capital, sin cobertura de calendario.
    rows=intraday_sample()
    _,history,_=experiment(rows,[])
    signal=example()[0][0]
    assert not history["model"]["P-L"]["trades"]
    blocked=next(x for x in history["model"]["P-L"]["decisions"]
                 if int(utc(x["end"]).timestamp())==signal.at)
    assert blocked["reason"]=="event"
    path=folder("bridge")
    e=Executor(Capital(path/"cap",1000000,"CASH",{"SIM":"g"}),
               PaperBroker(path/"broker",1000000),["P-L"],signal.at)
    e.prepare(signal,5,signal.at)
    # El ejecutor recibe el plan cuantitativo sin el contexto que lo vetó.
    record("R15","blocked",e.submit(signal,5,signal.at+1,signal.at))

    # Señal intradía y hora de publicación.
    rows[70]["available"]=rows[71]["end"]
    try:
        contexts(rows)
        stopped=False
    except ValueError:
        stopped=True
    record("R16",True,stopped)

    # Viernes 20:00 de Nueva York. La aprobación y la cotización son recientes.
    e=desk(folder("session"))
    t=int(utc("2024-03-09T01:00Z").timestamp())
    late=replace(S,at=t,expires=t+60)
    e.prepare(late,2,t)
    record("R17","blocked",e.submit(late,2,t+1,t))

    # Vencimiento de una propuesta que no llegó a SUBMITTING.
    e=desk(folder("expiry"))
    e.prepare(S,5,1000)
    try:
        e.submit(S,5,1031,1031)
    except ValueError:
        pass
    Supervisor(e).check(1500)
    record("R18",0,balances(e.cap.snapshot())["reserved"])

    # Una corrección de comisión no debe cargar una operación dos veces.
    e=start(folder("charge"))
    e.broker.event("fill",**FILL)
    for fee in (40,40,55):
        e.broker.event("fee",execution="f1",cents=fee)
        assert reconcile(e,1002)
    record("R19",1000000-2*9900-55,e.cap.snapshot()["settled"])

    # Los dos motores discrepan. El ciclo sí resuelve el conflicto, las solicitudes
    # individuales que recibe el ejecutor no comparten esa decisión.
    path=folder("conflict")
    e=Executor(Capital(path/"cap",1000000,"BORROW_SIM",{"AAA":"a"}),
               PaperBroker(path/"broker",1000000),["P-L","P-S"],1000)
    opposite=replace(SHORT,intent="opposite",price=10000,stop=10100)
    assert not resolve([S,opposite])[0]
    record("R20",[0,0],[e.prepare(x,1,1000)["qty"] for x in (S,opposite)])

    # Alarma por una cotización que envejece sin otro mensaje.
    e=start(folder("heartbeat"))
    e.broker.event("fill",**(FILL|{"qty":5}))
    sup=Supervisor(e)
    assert sup.check(1002)=="PAPER"
    assert sup.marks(1003,1003,{"AAA":9900})=="PAPER"
    record("R21","PAUSED_ENTRIES",sup.check(1603))
    return observations


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        result_set=probe(Path(tmp))
    print(json.dumps(result_set,ensure_ascii=False,indent=2))
