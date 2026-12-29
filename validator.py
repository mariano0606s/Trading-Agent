"""02. Validación de barras diarias al cierre de sesión."""
from collections import defaultdict
from datetime import date, timedelta
import math

from collector import PRICES, TIMES
from market import close, utc, NY, window


def check(r, cutoff, max_age):
    try:
        day = date.fromisoformat(r["session"])
        end = close(day)
        event, published, received, available = [utc(r[k]) for k in TIMES]
    except (ValueError, TypeError, OverflowError):
        return "invalid_time"
    if max(event, published, received, available) > cutoff:
        return "future"
    if event != end or not event <= published <= received <= available:
        return "invalid_time"
    if day == cutoff.astimezone(NY).date() and cutoff - event > timedelta(minutes=max_age):
        return "stale"
    if not all((r[k] or "").strip() for k in ("asset_id", "symbol")):
        return "identity"
    r["symbol"]=r["symbol"].strip().upper()
    if r["status"] not in ("active", "suspended", "delisted"):
        return "status"
    try:
        values = {k: float(r[k]) for k in PRICES}
    except (ValueError, TypeError):
        return "missing_number"
    if not all(math.isfinite(x) for x in values.values()):
        return "non_finite"
    if values["split"] <= 0 or values["dividend"] < 0 or values["adjusted_close"] <= 0:
        return "corporate_action"
    if any(values[k] <= 0 for k in PRICES if k != "dividend"):
        return "non_positive"
    if not values["volume"].is_integer() or values["ask"] < values["bid"]:
        return "volume_or_quote"
    if not all(values["low"] <= values[k] <= values["high"] for k in ("open", "close")):
        return "ohlc"
    r.update(values, session=day, event_at=event, published_at=published,
             received_at=received, available_at=available)
    return None


def validate(rows, cutoff, max_age):
    groups = defaultdict(list)
    rejected = []
    valid = []
    for raw in rows:
        r = raw.copy()
        reason = check(r, cutoff, max_age)
        if reason:
            rejected.append(dict(raw, reason=reason))
        else:
            groups[r["asset_id"], r["session"]].append((raw, r))
    for group in groups.values():
        if len(group) > 1:
            rejected.extend(dict(raw, reason="duplicate") for raw, _ in group)
        else:
            valid.append(group[0][1])
    # Ajuste retrospectivo: dividendo por acción posterior al split.
    # Comparar factores consecutivos, sin usar el precio ajustado para filtrar.
    previous = {}
    checked = []
    originals = {r["row"]: r for r in rows}
    for r in sorted(valid, key=lambda x: (x["session"], x["asset_id"])):
        prior = previous.get(r["asset_id"])
        if prior and prior["session"] == window(r["session"])[-2]:
            base = prior["close"] / r["split"] - r["dividend"]
            expected = base * r["adjusted_close"] / r["close"]
            if not math.isclose(prior["adjusted_close"], expected, rel_tol=0.0005, abs_tol=0.01):
                rejected.append(dict(originals[r["row"]], reason="adjustment_mismatch"))
                continue
        previous[r["asset_id"]] = r
        checked.append(r)
    return checked, rejected
