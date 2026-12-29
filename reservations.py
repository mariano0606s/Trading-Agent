"""Reservas y movimientos atómicos de una única cuenta simulada por archivo."""
from contextlib import closing,contextmanager
from dataclasses import asdict
import json
import sqlite3
from continuity import attach,commit_record

from capital_risk import fit, monitor, veto
from ledger import (amount, balances, confirm_exit, enter, flow, new_book,
                    request_exit, settle, unit_value)
from portfolio import proposed_size, quote, resolve
from protocol import fingerprint


class Capital:
    def __init__(self,path,initial,profile,groups):
        self.path = path
        self.journal = None
        self.groups = dict(groups)
        setup = dict(initial=initial,profile=profile,groups=self.groups)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY, setup TEXT, state TEXT)")
            db.execute("""CREATE TABLE IF NOT EXISTS events(
                seq INTEGER PRIMARY KEY, ts INTEGER, action TEXT, detail TEXT, snapshot TEXT)""")
            db.execute("CREATE TABLE IF NOT EXISTS used(intent TEXT PRIMARY KEY)")
            db.execute("INSERT OR IGNORE INTO account VALUES(1,?,?)",
                       (fingerprint(setup),json.dumps(new_book(initial,profile))))
            if db.execute("SELECT setup FROM account").fetchone()[0]!=fingerprint(setup):
                raise ValueError("Configuración de la cuenta incompatible")

    @contextmanager
    def transaction(self,ts,*,cutoff=False):
        with closing(sqlite3.connect(self.path,timeout=10)) as db, db:
            cursor = attach(db,self.journal)
            state = json.loads(db.execute("SELECT state FROM account").fetchone()[0])
            # Un segundo sello tardío puede vetar el corte activo sin atrasar el reloj.
            if cutoff and type(ts) is int and ts==state.get("paper",{}).get("cutoff",{}).get("at"):
                ts=max(ts,state.get("clock",0))
            if type(ts) is not int or ts<state.get("clock",0):
                raise ValueError("Reloj de simulación inválido")
            state["clock"]=ts
            yield db,state
            payload=json.dumps(state)
            db.execute("UPDATE account SET state=?",(payload,))
            commit_record(db,cursor,payload)

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as db:
            return json.loads(db.execute("SELECT state FROM account").fetchone()[0])

    @staticmethod
    def log(db,b,action,detail):
        summary = balances(b)|{"mode":monitor(b)}
        db.execute("INSERT INTO events(ts,action,detail,snapshot) VALUES(?,?,?,?)",
                   (b["clock"],action,json.dumps(detail),json.dumps(summary)))

    def reserve(self,s,now,exact=None,*,cycle_fees=0):
        if type(cycle_fees) is not int or cycle_fees < 0:
            raise ValueError("Provisión de costos inválida")
        with self.transaction(now) as (db,b):
            if "paper" in b:
                raise ValueError("Se requiere el ejecutor PAPER")
            return self._reserve(db,b,s,now,exact,cycle_fees)

    def _reserve(self,db,b,s,now,exact,cycle_fees=0):
        def reject(reason):
            self.log(db,b,"reject",dict(signal=asdict(s),reason=reason))
            return dict(reason=reason,qty=0)
        if not db.execute("INSERT OR IGNORE INTO used VALUES(?)",(s.intent,)).rowcount:
            return reject("duplicate")
        risk_qty,upper = proposed_size(b,s)
        if exact is None:
            qty,limit = fit(b,s,upper,now,self.groups,cycle_fees)
            if not qty:
                return reject(veto(b,s,s.lot,now,self.groups,cycle_fees) or limit)
        else:
            qty,limit = exact,None
        reason = veto(b,s,qty,now,self.groups,cycle_fees)
        if reason:
            return reject(reason)
        q = quote(s,qty)
        expiry = min(now+30,s.expires,s.borrow_until if s.side<0 else s.expires)
        digest = fingerprint([asdict(s),qty,b["profile"],expiry])
        approval = dict(q,expires=expiry,approval=digest,by_risk=risk_qty,limit=limit,
                        cycle_fee_buffer=cycle_fees)
        if "paper" in b:
            approval["fixed"]=s.fixed
            approval["decision"]=b["paper"]["cycle"]["id"]
        b["orders"][s.intent]=approval
        self.log(db,b,"reserve",dict(signal=asdict(s),approval=approval))
        return approval

    def cycle(self,signals,now,reductions=()):
        if len({s.intent for s in signals})!=len(signals):
            raise ValueError("Identificador repetido en el ciclo")
        for symbol in reductions:
            self.move("request_exit",now,symbol)
        b = self.snapshot()
        blocked = set(b["positions"])|{o["symbol"] for o in b["orders"].values()}
        selected,skip = resolve(signals,blocked)
        if skip:
            with self.transaction(now) as (db,state):
                self.log(db,state,"skip",skip)
        results = {key:dict(qty=0,reason=v) for key,v in skip.items()}
        # Cota conservadora del costo de las otras entradas antes de cada fill.
        # Solo cambia el denominador de los límites. El libro cobra cada costo una vez.
        fees = {}
        for s in selected:
            _,upper = proposed_size(b,s)
            if upper and not veto(b,s,s.lot,now,self.groups):
                fees[s.intent] = quote(s,upper)["fees"]
        pending = sum(o["fees"] for o in b["orders"].values())
        slots = max(0,6-len(blocked))
        for s in selected:
            others = sorted((v for k,v in fees.items() if k!=s.intent),reverse=True)
            buffer = pending+sum(others[:max(0,slots-1)])
            results[s.intent]=self.reserve(s,now,cycle_fees=buffer)
        return results

    def fill(self,s,qty,now):
        with self.transaction(now) as (db,b):
            if "paper" in b:
                raise ValueError("PAPER requiere conciliacion")
            order = b["orders"].get(s.intent)
            if order is None:
                raise ValueError("Sin reserva")
            if fingerprint([asdict(s),qty,b["profile"],order["expires"]])!=order["approval"]:
                raise ValueError("Parámetros modificados")
            del b["orders"][s.intent]
            reason = "expired" if now>=order["expires"] else veto(b,s,qty,now,self.groups)
            if reason:
                self.log(db,b,"blocked",dict(intent=s.intent,reason=reason))
                return reason
            enter(b,order)
            self.log(db,b,"fill",order)
            return "filled"

    def move(self,action,now,*args):
        with self.transaction(now) as (db,b):
            if "paper" in b:
                raise ValueError("PAPER requiere supervisor y conciliador")
            if action=="mark":
                symbol,price = args
                amount(price)
                b["positions"][symbol]["mark"]=price
            elif action=="marks":
                prices, = args
                if set(prices)!=set(b["positions"]):
                    raise ValueError("Faltan precios de la cartera")
                for symbol,price in prices.items():
                    amount(price)
                    b["positions"][symbol]["mark"]=price
            elif action=="cancel":
                del b["orders"][args[0]]
            elif action=="period":
                if args[0] not in ("day","week") or unit_value(b)<=0:
                    raise ValueError("Período inválido")
                b[args[0]]=str(unit_value(b))
            else:
                operations = dict(flow=flow,settle=settle,request_exit=request_exit,
                                  confirm_exit=confirm_exit)
                operations[action](b,*args)
            self.log(db,b,action,args)
            return b["mode"]
