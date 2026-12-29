"""11. Emisor de órdenes exclusivo del entorno PAPER interno."""
from dataclasses import asdict
import paper_decision as decision
from continuity import journal_path
from capital_risk import monitor,veto
from ledger import amount
from paper_broker import PaperBroker,ACCOUNT
from protocol import fingerprint

POLICY = "PAPER-2"
TERMINAL = {"FILLED","REJECTED","CANCELLED"}


def alert(p,ts,reason):
    p["recovery"]=True
    p["alerts"].append(dict(ts=ts,reason=reason))


class Executor:
    def __init__(self,capital,broker,approved,now):
        if type(broker) is not PaperBroker or broker.account!=ACCOUNT:
            raise ValueError("Solo mercado simulado")
        self.cap = capital
        capital.journal = journal_path(broker)
        self.broker = broker
        self.approved = frozenset(approved)
        self.policy = fingerprint([ACCOUNT,POLICY,sorted(self.approved),capital.groups])
        with capital.transaction(now) as (db,b):
            if "paper" in b:
                p = b["paper"]
                if p["policy"]!=self.policy:
                    raise ValueError("Política incompatible")
                alert(p,now,"restart")
            else:
                if b["orders"] or b["positions"] or b["pending"]:
                    raise ValueError("Se requiere un libro PAPER independiente")
                statement = broker.statement()
                if statement["initial"]!=b["settled"]:
                    raise ValueError("Saldo inicial incompatible")
                b["paper"]=dict(policy=self.policy,initial=b["settled"],tickets={},alerts=[],
                                pause=False,halt=False,recovery=bool(statement["revision"]),
                                revision=0,executions={},charges={},settled=[],marks={})
            capital.log(db,b,"startup",dict(account=ACCOUNT))

    def snapshot(self):
        return self.cap.snapshot()["paper"]

    def guard(self,b,entry):
        p = b["paper"]
        if entry and any(t["state"] in ("SUBMITTING","UNKNOWN")
                         for t in p["tickets"].values()):
            raise ValueError("Falta conciliar el envío anterior")
        if (self.broker.account!=ACCOUNT or p["policy"]!=self.policy or
                not self.broker.connected or p["recovery"] or p.get("review") or p["halt"] or monitor(b)=="HALTED"):
            raise ValueError("Envíos bloqueados")
        if entry and (p["pause"] or b["mode"]!="NORMAL"):
            raise ValueError("Entradas pausadas")

    def _invalidate(self,db,b,reason):
        p=b["paper"]
        p["cutoff"]["veto"]=p["cutoff"].get("veto") or reason
        p.pop("cycle",None)
        # Solo liberar intenciones sin evidencia de inicio de envío.
        released=[key for key in b["orders"] if key not in p["tickets"]]
        for key in released:
            del b["orders"][key]
        p["alerts"].append(dict(ts=b["clock"],reason=reason))
        self.cap.log(db,b,"reject",dict(reason=reason,cutoff=p["cutoff"],released=released))

    def seal_cycle(self,signals,rows,documents,now):
        with self.cap.transaction(now,cutoff=True) as (db,b):
            p=b["paper"]
            prior=p.get("cutoff",p.get("cycle",{}))
            try:
                signals,rows,documents=list(signals),list(rows),list(documents)
                request=fingerprint([[asdict(s) for s in signals],rows,documents,self.policy])
                if now==prior.get("at"):
                    if prior.get("request")==request and not prior.get("veto"):
                        return prior["id"]
                    reason="cycle_conflict"
                    error="Ciclo ya cerrado o vetado"
                else:
                    cycle=decision.seal(b,signals,rows,documents,self.policy)
                    reason=None
            except (TypeError,ValueError,KeyError,OverflowError,AttributeError) as exc:
                reason="invalid_context"
                error=f"Contexto inválido: {exc}"
            if reason is None:
                p.update(cycle=cycle,updates=[],cutoff=dict(at=now,request=request,id=cycle["id"]))
                self.cap.log(db,b,"cycle",cycle)
                return cycle["id"]
            if prior.get("at")!=now or "cutoff" not in p:
                p["cutoff"]=dict(at=now)
            self._invalidate(db,b,reason)
        # Confirmar la invalidación en el libro y el diario antes de informar el fallo.
        raise ValueError(error)

    def update_context(self,documents,now):
        with self.cap.transaction(now) as (db,b):
            p=b["paper"]
            if "cycle" not in p:
                raise ValueError("Sin ciclo")
            try:
                updates=p["updates"]+list(documents)
                fingerprint(updates)
                decision.Intelligence(p["cycle"]["documents"]+updates)
            except (ValueError,TypeError,KeyError,OverflowError):
                p.setdefault("cutoff",dict(at=p["cycle"]["at"]))
                self._invalidate(db,b,"invalid_context")
                p["recovery"]=True
                return False
            p["updates"]=updates
            self.cap.log(db,b,"context",dict(cycle=p["cycle"]["id"],updates=updates))
            return True

    def prepare(self,signal,qty,now):
        if signal.strategy not in self.approved:
            raise ValueError("Estrategia no aprobada")
        with self.cap.transaction(now) as (db,b):
            self.guard(b,True)
            reason=decision.check(b,signal,self.policy)
            if reason:
                self.cap.log(db,b,"reject",dict(signal=asdict(signal),reason=reason))
                return dict(qty=0,reason=reason)
            return self.cap._reserve(db,b,signal,now,qty)

    def submit(self,signal,qty,now,quote_at,timeout=False):
        result=self._stage_entry(signal,qty,now,quote_at)
        if isinstance(result,str):
            raise ValueError(result)
        return self._dispatch(result,now,timeout,signal)

    def _stage_entry(self,signal,qty,now,quote_at):
        with self.cap.transaction(now) as (db,b):
            self.guard(b,True)
            p = b["paper"]
            key = signal.intent
            if key in p["tickets"] or signal.strategy not in self.approved:
                raise ValueError("Duplicada o no aprobada")
            order = b["orders"].get(key)
            if not order or "decision" not in order:
                raise ValueError("Sin reserva del ciclo")
            reason=decision.check(b,signal,self.policy,order["decision"])
            if reason:
                self.cap.log(db,b,"reject",dict(intent=key,reason=reason))
                return reason
            digest = fingerprint([asdict(signal),qty,b["profile"],order["expires"]])
            if digest!=order["approval"]:
                raise ValueError("Requiere aprobación nueva")
            if not 0<=now-quote_at<=5 or now>=order["expires"]:
                raise ValueError("Cotización o autorización vencida")
            del b["orders"][key]
            reason = veto(b,signal,qty,now,self.cap.groups)
            b["orders"][key]=order
            if reason:
                raise ValueError(reason)
            ticket = dict(intent=key,account=ACCOUNT,exit=False,policy=self.policy,
                          symbol=signal.symbol,side=signal.side,price=signal.price,qty=qty,
                          approval=digest,quote_at=quote_at,decision=order["decision"])
            self.stage(db,b,ticket,order)
            return ticket

    def protect(self,key,symbol,qty,now,timeout=False):
        amount(qty)
        with self.cap.transaction(now) as (db,b):
            self.guard(b,False)
            pos = b["positions"].get(symbol)
            tickets = b["paper"]["tickets"]
            held = sum(o["ticket"]["qty"]-o["filled"] for o in tickets.values()
                       if o["ticket"]["exit"] and o["ticket"]["symbol"]==symbol
                       and o["state"] not in TERMINAL)
            if not pos or held+qty>pos["qty"]:
                raise ValueError("Cantidad de salida no disponible")
            if not db.execute("INSERT OR IGNORE INTO used VALUES(?)",(key,)).rowcount:
                raise ValueError("Salida duplicada")
            ticket = dict(intent=key,account=ACCOUNT,exit=True,policy=self.policy,
                          symbol=symbol,side=-pos["side"],price=pos["stop"],qty=qty)
            self.stage(db,b,ticket,None)
        return self._dispatch(ticket,now,timeout)

    def stage(self,db,b,ticket,order):
        b["paper"]["tickets"][ticket["intent"]] = dict(ticket=ticket,order=order,
                                                        state="SUBMITTING",filled=0)
        self.cap.log(db,b,"SUBMITTING",ticket)

    def _dispatch(self,ticket,now,timeout,signal=None):
        key = ticket["intent"]
        # SUBMITTING ya está confirmado. Serializar la última comprobación
        # con los interruptores del supervisor, sin reintentar ante incertidumbre.
        with self.cap.transaction(now) as (db,b):
            p = b["paper"]
            local = p["tickets"][key]
            if local["state"]!="SUBMITTING" or local["ticket"]!=ticket:
                raise ValueError("Envío no autorizado")
            try:
                self.guard(b,False)
                if not ticket["exit"] and (p["pause"] or b["mode"]!="NORMAL"):
                    raise ValueError("Entradas pausadas")
                if not ticket["exit"]:
                    reason=decision.check(b,signal,self.policy,ticket["decision"])
                    if reason:
                        raise ValueError(reason)
                self.broker.submit(ticket,timeout,expected=p["revision"])
                state = "ACKNOWLEDGED"
            except (TimeoutError,ConnectionError):
                state = "UNKNOWN"
                alert(p,now,"unknown:"+key)
            except ValueError as exc:
                # El simulador confirmó que no recibió una orden nueva.
                alert(p,now,str(exc))
                del p["tickets"][key]
                b["orders"].pop(key,None)
                self.cap.log(db,b,"blocked",dict(intent=key,reason=str(exc)))
                return "REJECTED"
            local["state"]=state
            self.cap.log(db,b,state,dict(intent=key))
            return state

    def cancel(self,key,now):
        with self.cap.transaction(now) as (db,b):
            t = b["paper"]["tickets"][key]
            if t["ticket"]["exit"] and (b["paper"]["halt"] or b["mode"]=="HALTED"):
                raise ValueError("Conservar protección durante bloqueo")
            if t["state"] not in ("ACKNOWLEDGED","PARTIALLY_FILLED"):
                raise ValueError("Cancelación requiere conciliación")
            t["state"]="CANCEL_PENDING"
            self.cap.log(db,b,"CANCEL_PENDING",dict(intent=key))
        try:
            self.broker.event("cancel",intent=key)
        except (ConnectionError,ValueError) as exc:
            with self.cap.transaction(now) as (db,b):
                alert(b["paper"],now,"cancel_unknown:"+key)
                self.cap.log(db,b,"cancel_unknown",dict(intent=key,reason=str(exc)))
