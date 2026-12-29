"""Contexto de investigación para un activo preseleccionado, sesión regular XNYS."""
from collections import defaultdict
from datetime import timedelta
from functools import lru_cache
from math import isfinite
from statistics import fmean, pstdev

from market import NY, calendar, close, utc, window

STEP = timedelta(minutes=15)
REFERENCES = set("SPY QQQ IWM XLK XLF XLV XLE XLI XLY XLP XLU XLB XLRE XLC VIX".split())


@lru_cache(maxsize=2048)
def grid(day):
    start = calendar(day.year).session_open(day.isoformat()).to_pydatetime()
    return tuple(start + STEP*i for i in range(1, (close(day)-start)//STEP+1))


def validate_panel(rows):
    if not rows:
        raise ValueError("Panel vacío")
    symbol = rows[0]["symbol"]
    if not symbol or symbol.strip().upper() in REFERENCES:
        raise ValueError("Referencia no negociable")
    previous = None
    for r in rows:
        t = utc(r["end"])
        d = t.astimezone(NY).date()
        times = grid(d)
        if previous is None:
            expected = times[0]
        elif previous.date() == d:
            expected = previous + STEP
        else:
            if previous != close(window(d)[-2]):
                raise ValueError("Sesión incompleta o ausente")
            expected = times[0]
        if t not in times or t != expected:
            raise ValueError("Hueco o duplicado de vela")
        if utc(r["available"]) != t:
            raise ValueError("LOOK_AHEAD o marca temporal inválida")
        if r["symbol"] != symbol or r["kind"] != "US_STOCK":
            raise ValueError("Se requiere una sola acción")
        for k in ("open","high","low","close","volume","spy","sector","vix","breadth","corr"):
            if not isinstance(r[k],(int,float)) or not isfinite(r[k]):
                raise ValueError("Dato ausente o no finito")
        if not (0 < r["low"] <= min(r["open"],r["close"]) <= max(r["open"],r["close"]) <= r["high"]
                and min(r["volume"],r["spy"],r["sector"],r["vix"]) > 0
                and 0 <= r["breadth"] <= 1 and -1 <= r["corr"] <= 1):
            raise ValueError("Panel inválido")
        if type(r["event"]) is not bool:
            raise ValueError("Calendario de eventos desconocido")
        previous = t
    if previous != close(previous.date()):
        raise ValueError("Sesión final incompleta")


def contexts(rows):
    validate_panel(rows)
    history = defaultdict(list)
    frames, prices, ranges = [], [], []
    ema = hour = four = daily = None
    for i,r in enumerate(rows):
        t = utc(r["end"])
        times = grid(t.date())
        slot = times.index(t)
        if slot == 0:
            hour = None
        c = r["close"]
        prev = prices[-1] if prices else c
        ranges.append(max(r["high"]-r["low"],abs(r["high"]-prev),abs(r["low"]-prev)))
        old = ema
        ema = c if ema is None else ema + 2/51*(c-ema)
        prices.append(c)
        if (slot+1)%4 == 0:
            hour = c/rows[i-3]["open"]-1
        if slot == 15:
            four = c/rows[i-15]["open"]-1
        volumes = history[slot]
        f = None
        if i >= 49 and volumes and None not in (hour,four,daily):
            mean,sd = fmean(prices[-20:]),pstdev(prices[-20:])
            prior = rows[i-20:i]
            f = dict(ema=ema,slope=ema-old,atr=fmean(ranges[-14:]),mean=mean,
                     z=(c-mean)/sd if sd else None,rvol=r["volume"]/fmean(volumes[-20:]),
                     high=max(x["high"] for x in prior),low=min(x["low"] for x in prior),
                     rs=c/prev-r["spy"]/rows[i-1]["spy"],
                     sector_rs=c/prev-r["sector"]/rows[i-1]["sector"],
                     market=r["spy"]/rows[i-4]["spy"]-1,sector=r["sector"]/rows[i-4]["sector"]-1,
                     hour=hour,four=four,daily=daily)
        volumes.append(r["volume"])
        if t == times[-1]:
            daily = c/rows[i-slot]["open"]-1
        frames.append(f)
    return frames
