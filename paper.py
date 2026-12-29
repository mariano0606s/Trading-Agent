"""Recorrido reproducible del ciclo de órdenes. Solo datos sintéticos."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from paper_sample import inputs
from capital import example
from capital_risk import clusters
from collector import archive
from ledger import balances
from paper_broker import ACCOUNT,PaperBroker
from paper_execution import Executor
from paper_supervisor import Supervisor,restore
from reservations import Capital
from strategies import encode


def scenario(folder,profile):
    signals,series = example()
    s = next(x for x in signals if x.intent==("P-L" if profile=="CASH" else "short"))
    now = s.at
    cap = Capital(folder/"ledger.sqlite",1000000,profile,clusters(series))
    market = PaperBroker(folder/"market.sqlite",1000000)
    e = Executor(cap,market,[s.strategy],now)
    sup = Supervisor(e)
    trace = []

    def point(label):
        state = e.cap.snapshot()
        p = state["paper"]
        trace.append(dict(stage=label,ts=state["clock"],balances=balances(state),
                          positions={k:v["qty"]*v["side"] for k,v in state["positions"].items()},
                          recovery=p["recovery"],paused=p["pause"],halted=p["halt"],
                          orders={k:v["state"] for k,v in p["tickets"].items()}))

    e.seal_cycle([s],*inputs([s]),now)
    reservation = e.prepare(s,5,now)
    if reservation["qty"]!=5:
        raise RuntimeError("Reserva rechazada")
    point("reserved")
    e.submit(s,5,now+1,now,timeout=True)
    point("timeout")
    market.connected=False
    sup.check(now+2)
    point("disconnected")
    market.connected=True
    fill = dict(intent=s.intent,execution="E1",qty=2,price=s.price,version=1)
    market.event("fill",**fill)
    market.event("fill",**fill)
    e = Executor(cap,market,[s.strategy],now+3)
    sup = Supervisor(e)
    sup.check(now+4)
    point("recovered_partial")
    e.cancel(s.intent,now+5)
    market.event("fill",**(fill|dict(execution="E2",qty=1)))
    sup.check(now+6)
    point("cancel_pending")
    market.event("confirm",intent=s.intent)
    market.event("correct",**(fill|dict(price=s.price-s.side,version=2)))
    market.event("fee",execution="E1",cents=50)
    market.event("fee",execution="E2",cents=5+3*(s.loan_cost or 0))
    sup.check(now+7)
    point("cancelled")
    sup.restrict(now+8,"pause","Control de nuevas entradas")
    e.protect("protect",s.symbol,3,now+9)
    sup.check(now+10)
    point("protected")
    backup = sup.backup(folder/"backup")
    # Interrumpir el proceso local. El mercado conserva lo sucedido mientras tanto.
    market.event("fill",intent="protect",execution="E3",qty=3,price=s.stop-2*s.side,version=1)
    market.event("fee",execution="E3",cents=50)
    market = PaperBroker(folder/"market.sqlite",1000000)
    sup = restore(backup,folder/"restored.sqlite",market,now+11)
    e = sup.executor
    point("restored_exit")
    market.event("settle",execution="E3")
    sup.check(now+12)
    point("settled")
    sup.restrict(now+13,"halt","Fin de la prueba")
    point("halted")
    final = e.cap.snapshot()
    statement = market.statement()
    if (final["positions"] or final["orders"] or final["pending"] or
            final["settled"]!=statement["cash"] or len(final["paper"]["executions"])!=3):
        raise RuntimeError("Conciliación final fallida")
    with closing(sqlite3.connect(e.cap.path)) as db:
        events = [dict(seq=i,ts=t,action=a,detail=json.loads(d),snapshot=json.loads(b))
                  for i,t,a,d,b in db.execute("SELECT * FROM events ORDER BY seq")]
    modules = ("paper","paper_decision","paper_sample","continuity","paper_broker","paper_execution","reconcile","paper_supervisor",
               "reservations","ledger","capital_risk","portfolio","capital")
    version = {k:sha256(Path(__file__).with_name(k+".py").read_text(encoding="utf8").encode()).hexdigest()
               for k in modules}
    return dict(account=ACCOUNT,profile=profile,mode="PAPER",live_authorized=False,
                synthetic=True,unit="USD cents",code=version,trace=trace,events=events,
                statement=statement,alerts=final["paper"]["alerts"])


def run(root,profile):
    if profile not in ("CASH","BORROW_SIM"):
        raise ValueError("Perfil inválido")
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        report = encode(scenario(directory,profile))
        output = root/sha256(report).hexdigest()
        for name in ("market.sqlite","market.sqlite.continuity.sqlite","ledger.sqlite","restored.sqlite","backup/ledger.sqlite","backup/config.json"):
            target = output/name
            if not target.exists():
                archive(target,(directory/name).read_bytes())
        archive(output/"report.json",report)
        return output/"report.json"


if __name__=="__main__":
    parser = argparse.ArgumentParser(description="Prueba local de órdenes simuladas")
    parser.add_argument("--demo",action="store_true",required=True)
    parser.add_argument("--account",choices=["CASH","BORROW_SIM"],default="CASH")
    parser.add_argument("--root",type=Path,default=Path("data/paper"))
    args = parser.parse_args()
    path = run(args.root,args.account)
    result = json.loads(path.read_bytes())
    for stage in result["trace"]:
        print(stage["stage"],stage["orders"],"Reserva USD",stage["balances"]["reserved"]/100)
    print("Saldo final USD",result["statement"]["cash"]/100)
    print(path)
