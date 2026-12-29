"""15. Interruptores locales, alertas y restauración en otra base."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from continuity import replay
from paper_decision import stale

from ledger import amount, balances
from paper_execution import Executor,alert
from reconcile import reconcile
from reservations import Capital


class Supervisor:
    def __init__(self,executor):
        self.executor = executor

    def restrict(self,now,level,reason):
        if level not in ("pause","halt") or not reason.strip():
            raise ValueError("Se requiere nivel y motivo")
        cap = self.executor.cap
        with cap.transaction(now) as (db,b):
            p = b["paper"]
            p[level]=True
            p["alerts"].append(dict(ts=now,reason=reason,level=level))
            cap.log(db,b,"operator_"+level,dict(reason=reason))

    def marks(self,now,asof,prices):
        """Valorar la cartera completa con una instantánea del reloj simulado."""
        cap = self.executor.cap
        with cap.transaction(now) as (db,b):
            p = b["paper"]
            if not 0<=now-asof<=5 or prices.keys()!=b["positions"].keys():
                p["pause"]=True
                p["invalid_data"]=True
                p["alerts"].append(dict(ts=now,reason="invalid_market_data"))
                cap.log(db,b,"invalid_market_data",dict(asof=asof))
            else:
                p["invalid_data"]=False
                for symbol,price in prices.items():
                    amount(price)
                    pos = b["positions"][symbol]
                    pos["mark"]=price
                    p["marks"][symbol]=dict(price=price,intent=pos["intent"],asof=asof)
                p["last_positions"]=b["positions"]
                cap.log(db,b,"marks",dict(asof=asof,prices=prices))
        return self.check(now)

    @staticmethod
    def _watch(p,now):
        if "heartbeat" in p and now-p["heartbeat"]>5 and not p["heartbeat_lost"]:
            p.update(heartbeat_lost=True,pause=True)
            p["alerts"].append(dict(ts=now,reason="heartbeat_lost",last=p["heartbeat"]))

    def heartbeat(self,now):
        cap=self.executor.cap
        with cap.transaction(now) as (db,b):
            p=b["paper"]
            self._watch(p,now)
            p["heartbeat"]=now
            p["heartbeat_lost"]=False
            cap.log(db,b,"heartbeat",dict(ts=now))

    def check(self,now):
        e = self.executor
        ok = reconcile(e,now)
        with e.cap.transaction(now) as (db,b):
            p = b["paper"]
            self._watch(p,now)
            if stale(b) and not p.get("invalid_data"):
                p.update(pause=True,invalid_data=True)
                p["alerts"].append(dict(ts=now,reason="stale_marks"))
            for key,order in list(b["orders"].items()):
                if key not in p["tickets"] and order["expires"]<=now:
                    del b["orders"][key]
                    e.cap.log(db,b,"expired",dict(intent=key))
            bal = balances(b)
            if b["mode"]=="HALTED" or bal["settled"]<0:
                if not p["halt"]:
                    alert(p,now,"critical_balance_or_drawdown")
                p["halt"]=True
            if b["mode"] in ("PAUSED","REDUCE_ONLY") and not p["pause"]:
                p["pause"]=True
                p["alerts"].append(dict(ts=now,reason=b["mode"]))
            status = ("HALTED" if p["halt"] else "RECOVERY" if not ok or p["recovery"] or p.get("review")
                      else "REDUCE_ONLY" if b["mode"]=="REDUCE_ONLY"
                      else "PAUSED_ENTRIES" if p["pause"] else "PAPER")
            e.cap.log(db,b,"health",dict(status=status))
            return status

    def resume(self,now,reason):
        if not reason.strip() or not reconcile(self.executor,now):
            raise ValueError("Revisión y conciliación obligatorias")
        cap = self.executor.cap
        with cap.transaction(now) as (db,b):
            p = b["paper"]
            if "heartbeat" in p and now-p["heartbeat"]>5:
                raise ValueError("Sin latido vigente")
            if b["mode"]!="NORMAL" or p["recovery"] or stale(b) or p.get("invalid_data") or balances(b)["settled"]<0:
                raise ValueError("Veto de riesgo")
            p.update(pause=False,halt=False,review=False)
            cap.log(db,b,"operator_resume",dict(reason=reason))

    def backup(self,folder):
        folder = Path(folder)
        folder.mkdir(parents=True,exist_ok=False)
        e = self.executor
        target = folder/"ledger.sqlite"
        with closing(sqlite3.connect(e.cap.path)) as src, closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
            b = json.loads(dst.execute("SELECT state FROM account").fetchone()[0])
        config = dict(initial=b["paper"]["initial"],profile=b["profile"],groups=e.cap.groups,
                      approved=sorted(e.approved),policy=e.policy,
                      checksum=sha256(target.read_bytes()).hexdigest())
        (folder/"config.json").write_text(json.dumps(config,sort_keys=True),encoding="utf8")
        return folder


def restore(folder,target,broker,now):
    source = Path(folder)/"ledger.sqlite"
    config = json.loads((Path(folder)/"config.json").read_text(encoding="utf8"))
    if sha256(source.read_bytes()).hexdigest()!=config["checksum"]:
        raise ValueError("Copia alterada")
    with closing(sqlite3.connect(source)) as src:
        if src.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("Copia corrupta")
        Path(target).touch(exist_ok=False)
        with closing(sqlite3.connect(target)) as dst:
            src.backup(dst)
    replay(target,broker)
    cap = Capital(target,config["initial"],config["profile"],config["groups"])
    e = Executor(cap,broker,config["approved"],now)
    if e.policy!=config["policy"]:
        raise ValueError("Política incompatible")
    supervisor = Supervisor(e)
    supervisor.check(now)
    return supervisor
