"""Mercado de pruebas local. Sin transporte de red ni credenciales."""
from contextlib import closing
from copy import deepcopy
import json
import sqlite3

from ledger import amount

ACCOUNT = "INTERNAL-PAPER"
ACTIVE = {"ACKNOWLEDGED","PARTIALLY_FILLED","CANCEL_PENDING"}


class PaperBroker:
    def __init__(self,path,initial,account=ACCOUNT,mode="PAPER"):
        if account!=ACCOUNT or mode!="PAPER":
            raise ValueError("Solo simulador interno")
        amount(initial)
        self.path = path
        self.connected = True
        self.account = account
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS exchange(id INTEGER PRIMARY KEY, data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY, event TEXT)")
            state = dict(account=account,initial=initial,cash=initial,positions={},orders={},
                         executions={},charges={},settled=[],revision=0)
            db.execute("INSERT OR IGNORE INTO exchange VALUES(1,?)",(json.dumps(state),))
            if self._read(db)["initial"] != initial:
                raise ValueError("Saldo inicial incompatible")

    def _read(self,db):
        return json.loads(db.execute("SELECT data FROM exchange WHERE id=1").fetchone()[0])

    def statement(self):
        if not self.connected:
            raise ConnectionError("Sin conexión simulada")
        with closing(sqlite3.connect(self.path)) as db:
            return self._read(db)

    def event(self,action,**payload):
        if not self.connected:
            raise ConnectionError("Sin conexión simulada")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            state = self._read(db)
            if not self._apply(state,action,payload):
                return False
            state["revision"] += 1
            db.execute("INSERT INTO journal VALUES(?,?)",
                       (state["revision"],json.dumps(dict(action=action,data=payload))))
            db.execute("UPDATE exchange SET data=? WHERE id=1",(json.dumps(state),))
            return True

    def submit(self,ticket,timeout=False,expected=None):
        if ticket.get("account")!=ACCOUNT or self.account!=ACCOUNT:
            raise ValueError("Cuenta no permitida")
        self.event("submit",ticket=deepcopy(ticket),expected=expected)
        if timeout:
            raise TimeoutError("Respuesta omitida tras aceptar")

    @staticmethod
    def _apply(s,action,p):
        if action=="submit":
            if p.get("expected") is not None and s["revision"]!=p["expected"]:
                raise ValueError("El extracto cambió, conciliar antes de enviar")
            t = p["ticket"]
            key = t["intent"]
            if key in s["orders"] or t["account"]!=ACCOUNT:
                raise ValueError("Orden duplicada o cuenta incorrecta")
            amount(t["qty"])
            amount(t["price"])
            if t["side"] not in (-1,1):
                raise ValueError("Dirección")
            s["orders"][key] = dict(ticket=t,state="ACKNOWLEDGED",filled=0)
            return True
        if action=="settle":
            ref = p["execution"]
            if ref in s["settled"]:
                return False
            if not s["orders"][s["executions"][ref]["intent"]]["ticket"]["exit"]:
                raise ValueError("No es una salida")
            s["settled"].append(ref)
            return True
        if action=="dividend":
            key,symbol,cents=p["id"],p["symbol"],p["cents"]
            if not isinstance(key,str) or not key:
                raise ValueError("Identificador de dividendo")
            amount(cents)
            dividends=s.setdefault("dividends",{})
            if key in dividends:
                if dividends[key]["event"]!=p:
                    raise ValueError("Dividendo contradictorio")
                return False
            value=s["positions"].get(symbol,0)*cents
            if not value:
                raise ValueError("Sin posicion en la fecha de corte")
            dividends[key]=dict(event=p,amount=value)
            s["cash"]+=value
            return True
        if action=="fee":
            ref,cents = p["execution"],p["cents"]
            if ref not in s["executions"] or type(cents)!=int or cents<0:
                raise ValueError("Comisión inválida")
            if s["charges"].get(ref)==cents:
                return False
            s["cash"] -= cents-s["charges"].get(ref,0)
            s["charges"][ref]=cents
            return True
        order = s["orders"][p["intent"]]
        ticket = order["ticket"]
        status = order["state"]
        if action in ("cancel","confirm","reject"):
            if status=="FILLED" and action=="confirm":
                return False
            if status not in ACTIVE or (action=="confirm" and status!="CANCEL_PENDING"):
                raise ValueError("Transición inválida")
            order["state"]={"cancel":"CANCEL_PENDING","confirm":"CANCELLED","reject":"REJECTED"}[action]
            return True
        if action not in ("fill","correct"):
            raise ValueError("Evento inválido")
        ref = p["execution"]
        old = s["executions"].get(ref)
        if old==p:
            return False
        if action=="correct":
            if not old or old["intent"]!=p["intent"] or p["version"]!=old["version"]+1:
                raise ValueError("Corrección fuera de secuencia")
        elif old or status not in ACTIVE or p["version"]!=1:
            raise ValueError("Ejecución duplicada o fuera de estado")
        qty,price = p["qty"],p["price"]
        amount(qty)
        amount(price)
        side,symbol = ticket["side"],ticket["symbol"]
        if not ticket["exit"] and side*(price-ticket["price"])>0:
            raise ValueError("Precio fuera del límite")
        delta = qty-(old["qty"] if old else 0)
        if order["filled"]+delta>ticket["qty"]:
            raise ValueError("Sobrejecución")
        order["filled"] += delta
        s["cash"] -= side*(qty*price-(old["qty"]*old["price"] if old else 0))
        s["positions"][symbol] = s["positions"].get(symbol,0)+side*delta
        s["executions"][ref]=p
        if order["filled"]==ticket["qty"]:
            order["state"]="FILLED"
        elif status not in ("CANCEL_PENDING","CANCELLED","REJECTED"):
            order["state"]="PARTIALLY_FILLED"
        return True
