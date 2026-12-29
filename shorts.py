"""08. Préstamo de investigación, separado de cualquier permiso real."""
from math import isfinite
from market import utc
from intraday import STEP
from patterns import pattern


def borrow_reason(snapshot, instant, account):
    if account != "BORROW_SIM":
        return "cash_or_no_permission"
    if not snapshot or snapshot.get("eligible") is not True:
        return "not_shortable"
    if snapshot.get("recall") is not False:
        return "recall"
    if type(snapshot.get("shares")) is not int or snapshot["shares"] < 1:
        return "unavailable"
    rate = snapshot.get("annual_rate")
    if type(rate) not in (float,int) or not isfinite(rate) or rate < 0:
        return "unknown_fee"
    try:
        age = instant-utc(snapshot["asof"])
    except (KeyError,TypeError,ValueError):
        return "unknown_time"
    if not 0 <= age.total_seconds() <= STEP.total_seconds():
        return "stale_or_future"
    return None


def short_signal(name, bars, f, previous, rules, account):
    bar = bars[-1]
    veto = borrow_reason(bar.get("borrow"),utc(bar["end"]),account)
    return veto or pattern(name,-1,bars,f,previous,rules)


def borrow_cost(entry, snapshot):
    # Supuesto conservador de un día mínimo facturable para esta simulación.
    return entry*snapshot["annual_rate"]/360
