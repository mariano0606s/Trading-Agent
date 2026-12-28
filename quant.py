"""06. Variables diarias causales sobre series validadas por 02."""
from datetime import timedelta
import numpy as np
from market import close, window
from scanner import spread


def align(rows, protocol):
    series = []
    for asset in (protocol.asset, protocol.benchmark):
        bars = sorted((r for r in rows if r["asset_id"] == asset), key=lambda r:r["session"])
        if not bars or any(r["status"] != "active" for r in bars):
            raise ValueError("Serie incompleta o inactiva")
        if any(a["session"] != window(b["session"])[-2] for a,b in zip(bars,bars[1:])):
            raise ValueError("Hueco o duplicado de sesión")
        series.append(bars)
    if [r["session"] for r in series[0]] != [r["session"] for r in series[1]]:
        raise ValueError("Sesiones no sincronizadas")
    return list(zip(*series))


def features(pairs):
    result, prices, volumes, returns, index = [], [], [], [], []
    ema = atr = ready = None
    for i,(r,b) in enumerate(pairs):
        ready = max(t for t in (ready, r["available_at"], b["available_at"]) if t is not None)
        decision = close(r["session"]) + timedelta(minutes=10)
        if ready > decision:
            raise ValueError("LOOK_AHEAD: información posterior a la decisión")
        p = r["adjusted_close"]
        scale = p/r["close"]
        hi, lo = r["high"]*scale, r["low"]*scale
        prev = prices[-1] if prices else p
        tr = max(hi-lo, abs(hi-prev), abs(lo-prev))
        atr = tr if not i else (13*atr+tr)/14
        ema = p if not i else ema + 2/51*(p-ema)
        if i:
            returns.append(p/prev-1)
            index.append(b["adjusted_close"]/pairs[i-1][1]["adjusted_close"]-1)
        prices.append(p)
        if i >= 49:
            x,y = np.array(returns[-20:]), np.array(index[-20:])
            sd = np.std(prices[-20:])
            variable = np.ptp(y) > 0
            beta = float(np.cov(x,y)[0,1]/np.var(y,ddof=1)) if variable else None
            corr = float(np.corrcoef(x,y)[0,1]) if variable and np.ptp(x)>0 else None
            result.append(dict(session=str(r["session"]), decision=decision.isoformat(),
                available=ready.isoformat(), rows=[r["row"],b["row"]],
                ret=returns[-1], rs=returns[-1]-index[-1], roc20=p/prices[-21]-1,
                ema50=ema/scale, atr14=atr/scale, atr_pct=100*atr/p,
                rvol=float(r["volume"]/np.mean(volumes[-20:])),
                z20=float((p-np.mean(prices[-20:]))/sd) if sd else None,
                volatility=float(np.std(x,ddof=1)), beta=beta, correlation=corr,
                spread=spread(r["bid"],r["ask"])))
        else:
            result.append(None)
        volumes.append(r["volume"])
    return result
