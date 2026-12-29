"""12. Recalcular el libro desde ejecuciones confirmadas, no desde estados de orden."""
from collections import Counter
from copy import deepcopy
from ledger import balances
from paper_broker import ACCOUNT,ACTIVE
from paper_execution import alert


def project(b,statement):
    p = b["paper"]
    tickets = p["tickets"]
    if statement["account"]!=ACCOUNT or statement["initial"]!=p["initial"]:
        raise ValueError("account_mismatch")
    if set(statement["orders"])!=set(tickets):
        raise ValueError("unresolved_or_external_order")
    if statement["revision"]<p["revision"]:
        raise ValueError("old_statement")
    if not p["executions"].keys() <= statement["executions"].keys():
        raise ValueError("missing_execution")
    if not statement["charges"].keys() <= statement["executions"].keys():
        raise ValueError("unknown_charge")
    b["positions"]={}
    b["pending"]={}
    b["accrued"]={}
    b["settled"]=p["initial"]-sum(statement["charges"].values())+sum(
        d["amount"] for d in statement.get("dividends",{}).values())
    totals,earned = Counter(),Counter()
    for ref,fill in statement["executions"].items():
        key = fill["intent"]
        prior = p["executions"].get(ref)
        if prior and fill!=prior and fill["version"]<=prior["version"]:
            raise ValueError("execution_revision")
        t = tickets[key]
        symbol = t["ticket"]["symbol"]
        price,qty = fill["price"],fill["qty"]
        if qty<=0 or price<=0:
            raise ValueError("invalid_fill")
        if not t["ticket"]["exit"]:
            order=t["order"]
            fixed=order.get("fixed",order["fees"])
            unit=(order["fees"]-fixed)//order["qty"]
            # El simulador conserva el orden de ejecución incluso tras correcciones.
            estimate=qty*unit+(0 if totals[key] else fixed)
            earned[key]+=estimate
            if ref not in statement["charges"]:
                b["accrued"][ref]=estimate
        totals[key]+=qty
        pos = b["positions"].get(symbol)
        if t["ticket"]["exit"]:
            if not pos or pos["qty"]<qty or pos["side"]!=-t["ticket"]["side"]:
                raise ValueError("over_exit")
            basis = pos["basis"]*qty//pos["qty"]
            value = price*qty if pos["side"]==1 else basis-price*qty
            if ref in statement["settled"] or value<0:
                b["settled"]+=value
            else:
                b["pending"][ref]=value
            pos["basis"]-=basis
            pos["qty"]-=qty
            if not pos["qty"]:
                del b["positions"][symbol]
            else:
                pos["mark"]=price
        else:
            if pos and pos["intent"]!=key:
                raise ValueError("overlap")
            if not pos:
                pos = dict(t["order"],qty=0,basis=0,fees=0)
                b["positions"][symbol]=pos
            pos["qty"]+=qty
            pos["basis"]+=qty*price
            pos["mark"]=price
            if pos["side"]==1:
                b["settled"]-=qty*price
    protected = Counter()
    for key,t in tickets.items():
        remote = statement["orders"][key]
        if remote["ticket"]!=t["ticket"] or totals[key]!=remote["filled"]:
            raise ValueError("order_mismatch")
        left = t["ticket"]["qty"]-totals[key]
        status = remote["state"]
        if (left<0 or (left==0)!=(status=="FILLED") or
                status not in ACTIVE|{"CANCELLED","REJECTED","FILLED"}):
            raise ValueError("order_state")
        t.update(state=status,filled=totals[key])
        b["orders"].pop(key,None)
        if status in ACTIVE:
            if t["ticket"]["exit"]:
                protected[t["ticket"]["symbol"]]+=left
            else:
                order=t["order"]
                remaining_fee = order["fees"]-earned[key]
                b["orders"][key]=dict(order,qty=left,fees=remaining_fee,
                                      hold=left*order["price"]+remaining_fee)
    positions = {k:v["side"]*v["qty"] for k,v in b["positions"].items()}
    p["first_seen"]={pos["intent"]:p.get("first_seen",{}).get(pos["intent"],b["clock"])
                     for pos in b["positions"].values()}
    for symbol,mark in list(p["marks"].items()):
        pos = b["positions"].get(symbol)
        if pos and pos["intent"]==mark["intent"]:
            pos["mark"]=mark["price"]
        else:
            del p["marks"][symbol]
    if any(q>abs(positions.get(k,0)) for k,q in protected.items()):
        raise ValueError("excess_protection")
    if positions!={k:v for k,v in statement["positions"].items() if v}:
        raise ValueError("position_mismatch")
    bal = balances(b)
    if bal["settled"]+bal["pending"]+bal["restricted_proceeds"]!=statement["cash"]:
        raise ValueError("cash_mismatch")
    p["dividends"]=statement.get("dividends",{})
    p.update({k:statement[k] for k in ("executions","charges","settled","revision")})


def reconcile(executor,now):
    cap = executor.cap
    with cap.transaction(now) as (db,b):
        p = b["paper"]
        try:
            statement = executor.broker.statement()
            candidate = deepcopy(b)
            project(candidate,statement)
            if b["settled"]!=p.get("last_cash",p["initial"]):
                raise ValueError("local_cash_mismatch")
            if b["positions"]!=p.get("last_positions",{}):
                raise ValueError("local_position_mismatch")
        except (ValueError,ConnectionError,KeyError) as exc:
            alert(p,now,str(exc))
            cap.log(db,b,"mismatch",dict(reason=str(exc)))
            return False
        updated = candidate["paper"]
        updated.update(recovery=False,last_cash=candidate["settled"],
                       last_positions=deepcopy(candidate["positions"]))
        changes = {k:v for k,v in updated["executions"].items() if v!=p["executions"].get(k)}
        changed = updated["revision"]!=p["revision"] or p["recovery"]
        b.update(candidate)
        if changed:
            cap.log(db,b,"reconciled",dict(revision=updated["revision"],executions=changes,
                    charges=updated["charges"],states={k:v["state"] for k,v in updated["tickets"].items()}))
        return True
