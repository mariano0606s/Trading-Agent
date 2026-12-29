"""Experimento pareado. Ningún brazo accede al ejecutor de órdenes."""
from intraday import STEP,contexts
from market import utc
from market_intelligence import Intelligence
from patterns import Rules
from regime import classify
from strategies import VARIANTS,evaluate

ARMS = ("calendar","news","model")


def prepare(rows,agent):
    timeline = []
    panels = {k:[] for k in ARMS}
    for bar in rows:
        close = utc(bar["end"])
        info = agent.context(bar["symbol"],close)
        opening = agent.feed.calendar(bar["symbol"],close-STEP)
        # Los vetos de origen nunca se eliminan. Las noticias solo afectan entradas.
        entry = bar["event"] or bool(info["calendar"])
        protective = bar.get("open_event") is not False or bool(opening)
        flags = {}
        for arm in ARMS:
            if arm!="calendar":
                entry = entry or bool(info[arm])
            flags[arm]=entry
            panels[arm].append(bar|dict(event=entry,open_event=protective))
        timeline.append(info|dict(open_calendar=opening,blocked=flags))
    return panels,timeline


def experiment(rows,docs,account="CASH",responses=None):
    if account not in ("CASH","BORROW_SIM"):
        raise ValueError("Solo investigación")
    frames = contexts(rows)
    agent = Intelligence(docs,responses)
    panels,timeline = prepare(rows,agent)
    history,summary = {},{}
    rules = Rules()
    for arm,bars in panels.items():
        states = [classify(r,f,rules) for r,f in zip(bars,frames)]
        history[arm] = {v:evaluate(bars,frames,states,v,True,rules,account) for v in VARIANTS}
    for v in VARIANTS:
        stats = {arm:history[arm][v]["summary"] for arm in ARMS}
        deltas = {}
        for prev,arm in zip(ARMS,ARMS[1:]):
            deltas[arm] = {k:stats[arm][k]-stats[prev][k] for k in ("net","count","drawdown","costs")}
        summary[v] = dict(arms=stats,increment=deltas)
    return summary,history,timeline
