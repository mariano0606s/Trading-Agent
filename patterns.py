"""07. Patrones confirmados al cierre. Los umbrales son hipótesis de trabajo."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rules:
    rvol: float = 1.5
    extreme: float = 2.0
    stop_atr: float = 1.5
    target_r: float = 2.0
    max_gap_atr: float = .5
    friction_bps: float = 5.0
    fee: float = .05
    trend: float = .002
    vix_pause: float = 30
    initial_cash: float = 10000


def pattern(name, sign, bars, f, previous, rules):
    a,b,r = bars
    c = r["close"]
    if r["event"]:
        return "event"
    if not f or not previous or f["atr"] <= 0:
        return "warmup"
    if name == "P":
        if sign*f["hour"] <= 0:
            return "hour_setup"
        if min(sign*f["rs"],sign*f["sector_rs"]) <= 0:
            return "relative_strength"
        if sign*(c-f["ema"]) <= 0 or sign*f["slope"] <= 0:
            return "trend"
        if sign*(b["close"]-a["close"]) >= 0 or b["volume"] >= a["volume"]:
            return "pullback"
        pivot = b["high"] if sign == 1 else b["low"]
        if sign*(c-pivot) <= 0:
            return "pivot"
    elif name == "B":
        level = f["high"] if sign == 1 else f["low"]
        if sign*(c-level) <= 0:
            return "range"
        if f["rvol"] <= rules.rvol:
            return "volume"
        if sign*f["rs"] <= 0:
            return "relative_strength"
    elif name == "M":
        if previous["z"] is None or sign*previous["z"] >= -rules.extreme:
            return "deviation"
        if sign*(c-b["close"]) <= 0 or sign*(f["mean"]-c) <= 0:
            return "recovery"
    else:
        raise ValueError("Patrón desconocido")
    return "signal"


def long_signal(name, bars, f, previous, rules):
    return pattern(name,1,bars,f,previous,rules)


def plan(name, sign, previous, bar, f, rules):
    ref = bar["close"]
    atr = f["atr"]
    stop = ref-sign*rules.stop_atr*atr
    if name == "P":
        stop = previous["low"]-.01 if sign == 1 else previous["high"]+.01
    elif name == "B":
        stop = (f["high"] if sign == 1 else f["low"])-sign*.1*atr
    target = f["mean"] if name == "M" else ref+rules.target_r*(ref-stop)
    return dict(reference=ref, stop=stop, target=target, max_gap=rules.max_gap_atr*atr,
                ttl={"P":16,"B":8,"M":4}[name], quantity=1, direction=sign)
