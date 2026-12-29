"""13. Ensayo de control de una acción por operación, sin acceso al tramo final."""
import json
import sqlite3
from protocol import fingerprint


def simulate(pairs, signals, bounds, p, *, multiplier=1, delay=0, threshold=None,
             liquidity=1.0, gap=0.0):
    start, stop = bounds
    if delay < 0 or stop > len(pairs) or start < 0 or start >= stop:
        raise ValueError("Ventana o retraso inválido")
    limit = p.threshold if threshold is None else threshold
    cash = p.initial_cash
    fee = multiplier*p.commission
    friction = multiplier*p.side_bps/10000
    ledger = []
    for i in range(start, stop):
        bar, ref = pairs[i]
        k = i-1-delay
        f = signals[k] if k >= 0 else None
        entry = bar["open"]*(1+friction)*(1+gap)
        before = cash
        reason = "warmup"
        if f:
            if f["rs"] <= limit:
                reason = "no_signal"
            elif pairs[k][0]["volume"]*liquidity < 100:
                reason = "illiquid"
            elif entry+2*fee > cash:
                reason = "cash"
            else:
                reason = "filled"
                exit_price = bar["close"]*(1-friction)
                cash = cash-entry-fee+exit_price-fee
        filled = reason == "filled"
        ledger.append(dict(session=str(bar["session"]), reason=reason,
            signal_session=f["session"] if f else None, execution_row=bar["row"],
            entry=entry if filled else None, exit=exit_price if filled else None,
            fees=2*fee if filled else 0, pnl=cash-before, cash=cash,
            daily=cash/before-1, benchmark=ref["adjusted_close"]/pairs[i-1][1]["adjusted_close"]-1 if i else 0))
    return ledger


def research(db_path, manifest, development, signals, protocol):
    windows = manifest["windows"]
    if len(development) != windows["final"][0] or len(signals) != len(development):
        raise ValueError("Acceso al conjunto reservado")
    key = fingerprint(manifest)
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS trials(
            id INTEGER PRIMARY KEY, protocol_id TEXT, manifest TEXT, state TEXT, result TEXT)""")
        from protocol import protect_sessions
        db.execute("BEGIN IMMEDIATE")
        protect_sessions(db,protocol.asset,[str(x["session"]) for x,_ in development],key)
        trial = db.execute("INSERT INTO trials(protocol_id,manifest,state) VALUES(?,?,?)",
                           (key,json.dumps(manifest,sort_keys=True),"STARTED")).lastrowid
        db.commit()
        try:
            runs = [simulate(development,signals,(start,end),protocol)
                    for _,start,end in windows["folds"]]
            result = [{"sessions":len(run),"profit":run[-1]["cash"]-protocol.initial_cash,
                       "trades":sum(x["reason"]=="filled" for x in run),
                       "ledger_hash":fingerprint(run)} for run in runs]
        except Exception:
            db.execute("UPDATE trials SET state='FAILED' WHERE id=?", (trial,))
            db.commit()
            raise
        db.execute("UPDATE trials SET state='FROZEN',result=? WHERE id=?",
                   (json.dumps(result),trial))
    return trial
