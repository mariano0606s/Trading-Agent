"""10. Veto sobre el libro completo, incluyendo entradas pendientes."""
from collections import Counter
from fractions import Fraction
from statistics import correlation
from math import isfinite

from ledger import balances,unit_value
from portfolio import quote

MODES = ("NORMAL","PAUSED","REDUCE_ONLY","HALTED")
# Hipótesis de estrés, en puntos básicos.
SHOCK = {1:800,-1:1500}
STRESS_LIMIT = 400
CLUSTER_LIMIT = 2000
CORR_THRESHOLD = .80


def clusters(series):
    # Retornos ya sincronizados por fecha; se enlazan también vecinos transitivos.
    labels = {name:name for name in series}
    for name,x in series.items():
        if len(x)<20 or not all(isfinite(v) for v in x) or max(x)==min(x):
            raise ValueError("Retornos insuficientes")
    for name,x in sorted(series.items()):
        for other,y in sorted(series.items()):
            if name >= other:
                continue
            if len(x)!=len(y):
                raise ValueError("Retornos desalineados")
            if abs(correlation(x,y)) >= CORR_THRESHOLD:
                old,new = labels[other],labels[name]
                labels = {k:new if v==old else v for k,v in labels.items()}
    return labels


def monitor(book):
    value = unit_value(book)
    high = max(Fraction(book["high"]),value)
    book["high"] = str(high)
    dd = 1-value/high
    day = 1-value/Fraction(book["day"])
    week = 1-value/Fraction(book["week"])
    b = balances(book)
    projected = b["gross"]+sum(o["qty"]*o["price"] for o in book["orders"].values())
    level = 0
    if (day >= Fraction(1,100) or week >= Fraction(2,100)
            or projected*100 > b["nav"]*60 or b["free"]*5 < b["nav"]):
        level = 1
    if dd >= Fraction(5,100) or projected > b["nav"] or b["free"] < 0:
        level = 2
    if dd >= Fraction(8,100) or value <= 0:
        level = 3
    book["mode"] = MODES[max(level,MODES.index(book["mode"]))]
    return book["mode"]


def portfolio_veto(book, orders, groups, fee_buffer=0):
    nav = balances(book)["nav"]-fee_buffer
    if nav <= 0:
        return "insolvent"
    if len({o["symbol"] for o in orders})>6:
        return "slots"
    sectors, correlated, exposure = Counter(),Counter(),Counter()
    gross = short = risk = stress = 0
    for o in orders:
        price = o.get("mark",o["price"])
        value = price*o["qty"]
        side = o["side"]
        gross += value
        if side < 0:
            short += value
        exposure[o["symbol"]]+=value
        if exposure[o["symbol"]]*100 > nav*(10 if side==1 else 5):
            return "symbol_limit"
        sectors[o["sector"]] += value
        if o["symbol"] not in groups:
            return "missing_correlation"
        correlated[groups[o["symbol"]]] += value
        remaining = max(0,side*(price-o["stop"]))+o["slip"]
        risk += remaining*o["qty"]+o["fees"]
        stress += value*SHOCK[side]+o["fees"]*10000
    if gross > nav:
        return "hard_cap"
    if gross*100 > nav*60:
        return "gross"
    if short*100 > nav*30:
        return "short_cap"
    if any(x*4 > nav for x in sectors.values()):
        return "sector"
    if any(x*10000 > nav*CLUSTER_LIMIT for x in correlated.values()):
        return "correlation"
    if risk*100 > nav*2:
        return "open_risk"
    if stress > nav*STRESS_LIMIT:
        return "stress"
    return None


def veto(book,s,qty,now,groups,fee_buffer=0):
    if monitor(book) != "NORMAL":
        return book["mode"]
    if not s.at <= now < s.expires:
        return "expired"
    if type(qty) is not int or qty<=0 or qty%s.lot or qty>s.liquidity:
        return "quantity"
    if s.side<0:
        if book["profile"]!="BORROW_SIM":
            return "no_short_permission"
        if qty>s.borrow or now>=s.borrow_until:
            return "borrow"
    orders = list(book["positions"].values())+list(book["orders"].values())
    if any(o["symbol"]==s.symbol for o in orders):
        return "occupied"
    b = balances(book)
    q = quote(s,qty)
    if q["risk"]*10000 > (b["nav"]-fee_buffer)*(50 if s.side==1 else 25):
        return "entry_risk"
    if (b["free"]-q["hold"])*5 < b["nav"]:
        return "cash_floor"
    return portfolio_veto(book,orders+[q],groups,fee_buffer)


def fit(book,s,upper,now,groups,fee_buffer=0):
    # Todas las restricciones de tamaño son monótonas en lotes enteros.
    low,high = 0,upper//s.lot
    cause = "zero_size"
    while low<high:
        mid = (low+high+1)//2
        reason = veto(book,s,mid*s.lot,now,groups,fee_buffer)
        if reason:
            cause,high = reason,mid-1
        else:
            low = mid
    return low*s.lot, cause if low*s.lot < upper or not low else None
