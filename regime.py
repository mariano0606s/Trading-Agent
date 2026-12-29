"""05. Clasificación fija en cada cierre, sin revisión retrospectiva."""


def classify(bar, f, rules):
    if bar["event"]:
        return "EVENT"
    if bar["vix"] >= rules.vix_pause or (bar["corr"] >= .9 and bar["vix"] >= 25):
        return "STRESS"
    if not f:
        return "WARMUP"
    if f["market"] >= rules.trend and f["sector"] > 0 and bar["breadth"] >= .55:
        return "BULL"
    if f["market"] <= -rules.trend and f["sector"] < 0 and bar["breadth"] <= .45:
        return "BEAR"
    if bar["vix"] < 13 and abs(f["market"]) < rules.trend/2:
        return "COMPRESSION"
    return "RANGE"


def permits(state, variant, filtered):
    if state in ("EVENT","STRESS","WARMUP"):
        return False
    if not filtered:
        return True
    return variant in {"BULL":("P-L","B-L"),"BEAR":("P-S","B-S"),
                       "RANGE":("M-L","M-S"),"COMPRESSION":("B-L","B-S")}[state]
