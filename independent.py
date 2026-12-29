"""14. Reproducción y controles independientes del ensayo congelado."""
import json
import math
import sqlite3
from dataclasses import asdict
import numpy as np

from market import utc
from protocol import partitions, fingerprint, protect_sessions
from quant import features
from research import simulate


def audit(pairs, submitted):
    canonical = features(pairs)
    if len(canonical) != len(submitted):
        raise ValueError("Longitud de indicadores inválida")
    for i,(a,b) in enumerate(zip(canonical, submitted)):
        if b and utc(b["available"]) > utc(b["decision"]):
            raise ValueError("LOOK_AHEAD: disponibilidad")
        if a != b:
            raise ValueError("LOOK_AHEAD o indicador alterado")
        if a:
            # Reconstrucción directa con dos cierres, sin columnas precalculadas.
            x,y = pairs[i]
            u,v = pairs[i-1]
            rs = x["adjusted_close"]/u["adjusted_close"]-y["adjusted_close"]/v["adjusted_close"]
            if not math.isclose(rs,a["rs"],abs_tol=1e-12):
                raise ValueError("Discrepancia de retorno relativo")
    return canonical


def interval(series, seed):
    rng = np.random.default_rng(seed)
    n = len(series)
    block = min(n,5)
    starts = rng.integers(0,n-block+1,size=(1000,math.ceil(n/block)))
    samples = series[(starts[:,:,None]+np.arange(block)).reshape(1000,-1)[:,:n]]
    return np.quantile(samples.mean(axis=1),[.025,.975]).tolist()


def metrics(ledger,p):
    trades = [r["pnl"] for r in ledger if r["reason"] == "filled"]
    gains = sum(max(x,0) for x in trades)
    losses = -sum(min(x,0) for x in trades)
    nav = np.array([p.initial_cash]+[r["cash"] for r in ledger])
    daily = np.array([r["daily"] for r in ledger])
    sd = float(daily.std(ddof=1)) if len(daily)>1 else 0
    return dict(trades=len(trades), net=float(nav[-1]-nav[0]), total=float(nav[-1]/nav[0]-1),
        benchmark=math.prod(1+r["benchmark"] for r in ledger)-1,
        exposure=len(trades)/len(ledger), win_rate=sum(x>0 for x in trades)/len(trades) if trades else None,
        expectancy=sum(trades)/len(trades) if trades else None,
        profit_factor=gains/losses if losses else None,
        sharpe=float(daily.mean()/sd*math.sqrt(252)) if sd else None,
        max_drawdown=float(max(1-nav/np.maximum.accumulate(nav))),
        daily_mean_ci95=interval(daily,p.seed))


def verify(db_path, trial, manifest, pairs, submitted, p):
    key = fingerprint(manifest)
    with sqlite3.connect(db_path) as db:
        db.execute("BEGIN IMMEDIATE")
        record = db.execute("SELECT protocol_id,manifest,state,result FROM trials WHERE id=?",
                            (trial,)).fetchone()
        if (not record or record[2] != "FROZEN" or record[0] != key or
                fingerprint(json.loads(record[1])) != key or manifest["protocol"] != asdict(p)
                or manifest["windows"] != partitions(len(pairs))):
            raise ValueError("Protocolo no congelado o modificado")
        dates=[str(x["session"]) for x,_ in pairs]
        if (dates!=manifest.get("sessions",dates) or len(set(dates))!=len(dates)
                or any(x["asset_id"]!=p.asset or y["asset_id"]!=p.benchmark
                       or x["session"]!=y["session"] for x,y in pairs)):
            raise ValueError("Identidad o sesiones modificadas")
        if "sessions" in manifest:
            digest=fingerprint([[str(r["session"]),r["asset_id"],r["open"],r["close"],
                                 r["adjusted_close"],r["volume"]]
                                for r,_ in pairs[manifest["windows"]["final"][0]:]])
            if digest!=manifest["dataset"]:
                raise ValueError("Datos finales modificados")
        protect_sessions(db,p.asset,dates,key,manifest["windows"]["final"])
        f = audit(pairs,submitted if submitted is not None else features(pairs))
        windows = manifest["windows"]
        for fold,saved in zip(windows["folds"],json.loads(record[3]),strict=True):
            _,start,stop = fold
            if fingerprint(simulate(pairs,f,(start,stop),p)) != saved["ledger_hash"]:
                raise ValueError("Validación irreproducible")
        dataset = manifest["dataset"]
        db.execute("INSERT OR IGNORE INTO reserved VALUES(?,?)",(dataset,key))
        if db.execute("SELECT protocol_id FROM reserved WHERE dataset=?",(dataset,)).fetchone()[0] != key:
            raise ValueError("Tramo final ya abierto bajo otro protocolo")
        db.commit()
    bounds = windows["final"]
    ledger = simulate(pairs,f,bounds,p)
    check_ledger(pairs,ledger,bounds,p)
    base = metrics(ledger,p)
    scenarios = {"cost_1.5":{"multiplier":1.5},"cost_2":{"multiplier":2},
                 "delay":{"delay":1},"illiquid":{"liquidity":0},"gap":{"gap":.02},
                 "lower":{"threshold":p.threshold-.001},"higher":{"threshold":p.threshold+.001}}
    stress = {name:metrics(simulate(pairs,f,bounds,p,**options),p)
              for name,options in scenarios.items()}
    failures = []
    for name,minimum in (("sharpe",p.min_sharpe),("profit_factor",p.min_profit_factor)):
        if base[name] is None or base[name] < minimum:
            failures.append(name)
    if base["max_drawdown"] > p.max_drawdown or base["net"] <= 0:
        failures.append("drawdown_or_net")
    if any(stress[k]["net"] <= 0 for k in ("cost_2","delay","lower","higher")):
        failures.append("fragile")
    if base["trades"] < p.min_trades or manifest["synthetic"]:
        verdict = "INSUFFICIENT_EVIDENCE"
    else:
        verdict = "REJECTED" if failures else "REVIEW_REQUIRED"
    return dict(verdict=verdict, failures=failures, metrics=base, stress=stress, ledger=ledger,
                validation=json.loads(record[3]), live_authorized=False)


def check_ledger(pairs,ledger,bounds,p):
    """Recalcular desde precios originales en decimal sin usar importes del motor."""
    from decimal import Decimal
    cash=Decimal(str(p.initial_cash))
    fee=Decimal(str(p.commission))
    spread=Decimal(str(p.side_bps))/10000
    for i,row in zip(range(*bounds),ledger,strict=True):
        bar=pairs[i][0]
        delta=Decimal(0)
        expected=dict(fees=0)
        if row["reason"]=="filled":
            if row["signal_session"]!=str(pairs[i-1][0]["session"]):
                raise ValueError("Error temporal")
            buy=Decimal(str(bar["open"]))*(1+spread)
            sell=Decimal(str(bar["close"]))*(1-spread)
            delta=sell-buy-2*fee
            expected.update(entry=buy,exit=sell,fees=2*fee)
        cash+=delta
        expected.update(pnl=delta,cash=cash)
        if row["session"]!=str(bar["session"]) or any(
                not math.isclose(row[k],float(v),rel_tol=1e-12,abs_tol=1e-8)
                for k,v in expected.items()):
            raise ValueError("Error contable independiente")
