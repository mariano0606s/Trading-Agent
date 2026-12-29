"""Casos artificiales para activar los seis patrones y contrastar los filtros."""
from datetime import timedelta
from intraday import grid
from market import calendar


def sample():
    rows = []
    price,spy,sector = 100.,500.,200.
    for day,d in enumerate(calendar(2024).sessions_in_range("2024-03-01","2024-04-10").date):
        side = (1,-1,0,0)[day%4]
        market = side if day%8 < 4 else (0 if side else 1)
        for slot,t in enumerate(grid(d)):
            opening = price
            if side:
                change = {10:-.22,11:.55}.get(slot,.15 if slot<16 else .01)*side
            else:
                change = {10:-1.5,11:.35,12:.5,13:.65}.get(slot,.01*(-1)**slot)
                change *= 1 if day%4 == 2 else -1
            price = round(price+change,4)
            spy += market*.4
            sector += market*.14
            loan = dict(eligible=True,shares=100,annual_rate=.036,recall=False)
            rows.append(dict(symbol="SIM",kind="US_STOCK",end=t.isoformat(),available=t.isoformat(),
                open=opening,close=price,high=max(opening,price)+.03,low=min(opening,price)-.03,
                volume=5000 if slot==11 and side and day%3 else 500 if slot==10 else 1000,
                spy=spy,sector=sector,vix=18,breadth=.5+market*.2,corr=.35,event=False,
                open_event=False,borrow=loan|{"asof":t.isoformat()},
                open_borrow=loan|{"asof":(t-timedelta(minutes=15)).isoformat()}))
    return rows
