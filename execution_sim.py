"""Ejecución simulada del primer precio de la vela siguiente. Sin conexión externa."""
from intraday import STEP, grid
from market import utc
from shorts import borrow_cost, borrow_reason


def exit_price(bar, order):
    s = order["direction"]
    worst,best = (bar["low"],bar["high"]) if s==1 else (bar["high"],bar["low"])
    if s*(bar["open"]-order["stop"]) <= 0:
        return bar["open"],"gap_stop"
    if s*(worst-order["stop"]) <= 0:
        return order["stop"],"stop"
    if s*(best-order["target"]) >= 0:
        return order["target"],"target"
    return None,None


def execute(rows, i, order, account, rules, cash):
    signal = utc(rows[i]["end"])
    if signal == grid(signal.date())[-1]:
        return None,"session_end"
    first = rows[i+1]
    if utc(first["end"])-STEP != signal:
        return None,"expired"
    s = order["direction"]
    raw = first["open"]
    k = rules.friction_bps/10000
    entry = raw*(1+s*k)
    if (abs(raw-order["reference"]) > order["max_gap"] or
            s*(entry-order["stop"]) <= 0 or s*(order["target"]-entry) <= 0):
        return None,"expired"
    if first.get("open_event") is not False:
        return None,"event_or_unknown"
    if entry+rules.fee > cash:
        return None,"cash"
    loan = 0
    rates = []
    if s < 0:
        snapshot = first.get("open_borrow")
        veto = borrow_reason(snapshot,signal,account)
        if veto:
            return None,veto
    for j in range(i+1,i+order["ttl"]+1):
        bar = rows[j]
        end = utc(bar["end"])
        price,reason = exit_price(bar,order)
        if j > i+1 and bar.get("open_event") is not False:
            price,reason = bar["open"],"event"
        if s < 0:
            snapshot=bar.get("open_borrow")
            if borrow_reason(snapshot,end-STEP,account):
                price,reason = bar["open"],"forced_cover"
            else:
                rates.append(dict(asof=snapshot["asof"],annual_rate=snapshot["annual_rate"]))
                # Un solo dia minimo, a la mayor tarifa observada durante la posicion.
                loan=max(loan,borrow_cost(entry,snapshot))
        if price is None and (end == grid(end.date())[-1] or j == i+order["ttl"]):
            price,reason = bar["close"],"close" if end == grid(end.date())[-1] else "timeout"
        if price is not None:
            exit_fill = price*(1-s*k)
            gross = s*(price-raw)
            net = s*(exit_fill-entry)-2*rules.fee-loan
            return dict(signal=rows[i]["end"],entry_bar=first["end"],exit_bar=bar["end"],
                        last_index=j,entry=entry,exit=exit_fill,reason=reason,gross=gross,
                        fees=2*rules.fee,borrow=loan,borrow_history=rates,friction=gross-s*(exit_fill-entry),
                        pnl=net,plan=order),"filled"
    raise RuntimeError("Posición sin salida")
