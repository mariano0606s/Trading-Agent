"""Decisión de entrada PAPER. El modelo solo puede añadir vetos."""
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import tomllib

from market import NY,calendar,close,window
from market_intelligence import Intelligence
from portfolio import resolve
from protocol import fingerprint
from scanner import scan
from validator import validate


def session(ts):
    at=datetime.fromtimestamp(ts,NY)
    day=at.date()
    cal=calendar(day.year)
    if cal.is_session(day.isoformat()) and cal.session_open(day.isoformat())<=at<close(day):
        return day


def seal(book,signals,rows,documents,policy):
    now=book["clock"]
    if not signals or len({s.intent for s in signals})!=len(signals) or any(s.at!=now for s in signals):
        raise ValueError("Ciclo incompleto o cortes incompatibles")
    at=datetime.fromtimestamp(now,NY)
    day=session(now)
    cfg=tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    universe=[]
    if day:
        prior=window(day)[-2]
        universe=scan(*validate(rows,at,cfg["max_age_minutes"]),prior,cfg)
    occupied=set(book["positions"])|{o["symbol"] for o in book["orders"].values()}
    winners,reasons=resolve(signals,occupied)
    intel=Intelligence(documents)
    evidence=dict(at=now,policy=policy,profile=book["profile"],config=cfg,
                  data=fingerprint(rows),universe=universe,signals=[asdict(s) for s in signals],
                  winners=[s.intent for s in winners],reasons=reasons,documents=documents,
                  context={s.symbol:intel.context(s.symbol,at) for s in signals})
    for s in winners:
        matches=[r for r in universe if r["symbol"]==s.symbol]
        if not day:
            reasons[s.intent]="market_closed"
        elif len(matches)!=1 or not matches[0]["accepted"]:
            reasons[s.intent]="ineligible"
        else:
            reason=veto_context(evidence["context"][s.symbol])
            if reason:
                reasons[s.intent]=reason
    return dict(evidence,id=fingerprint(evidence))


def veto_context(ctx):
    for key in ("calendar","news","model"):
        if ctx[key]:
            return key+":"+str(ctx[key][0])


def stale(book):
    p=book["paper"]
    for symbol,pos in book["positions"].items():
        mark=p["marks"].get(symbol,{})
        ts=mark.get("asof") if mark.get("intent")==pos["intent"] else p.get("first_seen",{}).get(pos["intent"])
        if ts is None or not 0<=book["clock"]-ts<=5:
            return True
    return False


def check(book,signal,policy,expected=None):
    p=book["paper"]
    if "heartbeat" in p and book["clock"]-p["heartbeat"]>5:
        return "heartbeat_lost"
    cutoff=p.get("cutoff",{})
    if cutoff.get("veto"):
        return cutoff["veto"]
    c=p.get("cycle")
    if not c or cutoff.get("id")!=c["id"] or c["at"]!=signal.at or (expected is not None and expected!=c["id"]):
        return "missing_cycle"
    if fingerprint({k:v for k,v in c.items() if k!="id"})!=c["id"]:
        return "cycle_changed"
    if policy!=c["policy"] or book["profile"]!=c["profile"]:
        return "policy_changed"
    if fingerprint(asdict(signal)) not in {fingerprint(s) for s in c["signals"]}:
        return "signal_changed"
    if signal.intent in c["reasons"]:
        return c["reasons"][signal.intent]
    if signal.intent not in c["winners"] or not session(book["clock"]):
        return "market_closed_or_unselected"
    if stale(book):
        return "stale_marks"
    docs=c["documents"]+p.get("updates",[])
    at=datetime.fromtimestamp(book["clock"],NY)
    return veto_context(Intelligence(docs).context(signal.symbol,at))
