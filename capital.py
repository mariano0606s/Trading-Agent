"""Demostración reproducible de asignación y estrés. Solo simulación local."""
from argparse import ArgumentParser
from contextlib import closing
from dataclasses import asdict,replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from capital_risk import clusters,SHOCK,STRESS_LIMIT,CLUSTER_LIMIT,CORR_THRESHOLD
from collector import archive
from ledger import balances,unit_value
from market import utc
from portfolio import Signal
from protocol import fingerprint
from reservations import Capital
from strategies import compare,encode,sample


def from_plan(intent,symbol,sector,variant,decision,liquidity,scores,**loan):
    plan = decision["plan"]
    if not plan or plan["direction"]!=(1 if variant.endswith("-L") else -1):
        raise ValueError("Plan incompatible")
    at = int(utc(decision["end"]).timestamp())
    return Signal(intent,symbol,sector,variant,round(100*plan["reference"]),
                  round(100*plan["stop"]),liquidity,at,at+300,scores=scores,**loan)


def example():
    panel = sample()
    histories,_,_ = compare(panel)
    decisions = {v:histories[v]["filtered"]["decisions"] for v in ("P-L","B-L")}
    i = next(i for i,d in enumerate(decisions["P-L"])
             if d["plan"] and decisions["B-L"][i]["plan"])
    signals = [from_plan(v,"SIM","tech",v,decisions[v][i],100,(score,)*5)
               for v,score in (("P-L",99),("B-L",70))]
    at = signals[0].at
    base = Signal("peer","PEER","tech","P-L",10000,9850,100,at,at+300,scores=(95,)*5)
    short = replace(base,intent="short",symbol="SHORTSIM",sector="retail",strategy="B-S",
                    price=5000,stop=5100,borrow=12,borrow_until=at+60,loan_cost=5,scores=(93,)*5)
    signals.extend([base,short])
    for symbol,score in (("CHIP",92),("ENERGY",91),("HEALTH",90),("BANK",89)):
        signals.append(replace(base,symbol=symbol,intent=symbol,sector=symbol,scores=(score,)*5))
    signals.extend([replace(base,intent="x",symbol="DUAL"),replace(short,intent="y",symbol="DUAL")])
    # Series sincronizadas artificiales con un grupo de tres activos correlacionados.
    series = {}
    for j,s in enumerate(signals):
        k = 1 if s.symbol in ("PEER","SIM","CHIP") else j+2
        series[s.symbol]=[((k*t)%31-15)/1000 for t in range(1,31)]
    return signals,series


def snapshot(c):
    b = c.snapshot()
    x = balances(b)
    return dict(x,mode=b["mode"],unit_value=str(unit_value(b)),
                gross_ratio=x["gross"]/x["nav"],net_ratio=x["net"]/x["nav"],
                symbols=sorted(b["positions"]))


def simulate(db,profile):
    signals,series = example()
    groups = clusters(series)
    at = signals[0].at
    c = Capital(db,1000000,profile,groups)
    decisions = c.cycle(signals,at)
    stages = {"reserved":snapshot(c)}
    for s in signals:
        qty = decisions[s.intent]["qty"]
        if qty and c.fill(s,qty,at+1)!="filled":
            raise RuntimeError("La revisión de la reserva no coincide")
    positions = c.snapshot()["positions"]
    stages["opened"]=snapshot(c)
    for j,shock in enumerate((400,1600,3000),2):
        prices = {symbol:o["price"]*(10000-o["side"]*shock)//10000
                  for symbol,o in positions.items()}
        c.move("marks",at+j,prices)
        stages[f"adverse_{shock}bp"]=snapshot(c)
    reopened = Capital(db,1000000,profile,groups)
    if reopened.snapshot()!=c.snapshot():
        raise RuntimeError("Estado no reproducible")
    source = {name:Path(__file__).with_name(name+".py").read_text(encoding="utf8")
              for name in ("capital","ledger","portfolio","capital_risk","reservations",
                           "strategies","patterns","regime","strategy_demo","intraday")}
    return dict(mode="RESEARCH",live_authorized=False,synthetic=True,profile=profile,
                currency="USD",unit="cent",code=fingerprint(source),
                signals=[asdict(s) for s in signals],groups=groups,returns=series,
                stress_bps=STRESS_LIMIT,shocks_bps=SHOCK,cluster_bps=CLUSTER_LIMIT,
                correlation_threshold=CORR_THRESHOLD,decisions=decisions,stages=stages)


def run(root,profile):
    with TemporaryDirectory() as tmp:
        db = Path(tmp)/"capital.sqlite"
        report = simulate(db,profile)
        with closing(sqlite3.connect(db)) as conn:
            report["events"] = [dict(seq=i,ts=t,action=a,detail=json.loads(d),snapshot=json.loads(s))
                                for i,t,a,d,s in conn.execute("SELECT * FROM events ORDER BY seq")]
        data = encode(report)
        folder = root/sha256(data).hexdigest()
        archive(folder/"report.json",data)
        if not (folder/"capital.sqlite").exists():
            archive(folder/"capital.sqlite",db.read_bytes())
        return folder/"report.json"


if __name__=="__main__":
    parser = ArgumentParser(description="Prueba sintética de capital en USD")
    parser.add_argument("--demo",action="store_true",required=True)
    parser.add_argument("--account",choices=["CASH","BORROW_SIM"],default="CASH")
    parser.add_argument("--root",type=Path,default=Path("data/capital"))
    args = parser.parse_args()
    path = run(args.root,args.account)
    result = json.loads(path.read_bytes())
    for name in ("reserved","opened","adverse_400bp","adverse_1600bp","adverse_3000bp"):
        b = result["stages"][name]
        print(name,b["mode"],"NAV USD",b["nav"]/100,"Libre USD",b["free"]/100)
    print(path)
