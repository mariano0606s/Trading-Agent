"""03. Elegibilidad de acciones al cierre, sin señales ni órdenes."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
import numpy as np

from intraday import REFERENCES
from market import window


def spread(bid, ask):
    b, a = Decimal(str(bid)), Decimal(str(ask))
    return float(2 * (a - b) / (a + b))


def liquidity(history):
    return float(np.mean([r["close"] * r["volume"] for r in history]))


def reference_ids(intervals,day):
    """Identidades de referencia con vigencia [start, end) en sesiones XNYS."""
    active=set()
    for interval in intervals:
        if not isinstance(interval,dict) or set(interval)!={"asset_id","start","end"}:
            raise ValueError("Intervalo de referencia incompleto")
        asset=interval["asset_id"]
        start=date.fromisoformat(interval["start"])
        end=date.fromisoformat(interval["end"])
        if not isinstance(asset,str) or not asset.strip() or start>=end:
            raise ValueError("Intervalo de referencia inválido")
        if start<=day<end:
            active.add(asset)
    return active


def scan(valid, rejected, day, cfg):
    sessions = window(day)
    references=reference_ids(cfg.get("reference_intervals",[]),day)
    history = defaultdict(dict)
    faults = defaultdict(list)
    for r in valid:
        history[r["asset_id"]][r["session"]] = r
        if r["session"]<=day and r["symbol"].strip().upper() in REFERENCES:
            references.add(r["asset_id"])
    for r in rejected:
        if r["reason"] != "future" and r["asset_id"]:
            faults[r["asset_id"]].append(r)
    decisions = []
    for asset in sorted(history.keys() | faults.keys()):
        bars = history[asset]
        now = bars.get(day)
        reasons = set()
        used = [bars[d] for d in sessions if d in bars]
        errors = [r for r in faults[asset] if r["session"] in {d.isoformat() for d in sessions}]
        if not now:
            reasons.add("missing_session")
        reasons.update(r["reason"] for r in errors)
        prior = [bars[d] for d in sessions[:-1] if d in bars]
        adv = gap = None
        if len(prior) != 20:
            reasons.add("insufficient_history")
        else:
            adv = liquidity(prior)
            if adv < cfg["min_dollar_volume"]:
                reasons.add("liquidity")
        if now:
            if asset in references:
                reasons.add("reference")
            if now["status"] != "active":
                reasons.add(now["status"])
            if now["close"] < cfg["min_price"]:
                reasons.add("price")
            if now["market_cap"] < cfg["min_cap"]:
                reasons.add("market_cap")
            gap = spread(now["bid"], now["ask"])
            if gap > cfg["max_spread"]:
                reasons.add("spread")
        decisions.append(dict(asset_id=asset, symbol=used[-1]["symbol"] if used else None,
                              accepted=not reasons, reasons=sorted(reasons),
                              dollar_volume_20=adv, spread=gap,
                              rows=[r["row"] for r in used],
                              rejected_rows=[r["row"] for r in errors]))
    return decisions
