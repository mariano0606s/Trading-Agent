"""Insumos sintéticos explícitos para los recorridos locales."""
from datetime import datetime,timedelta
from market import NY,close,window


def inputs(signals):
    now=datetime.fromtimestamp(signals[0].at,NY)
    t=now.isoformat()
    docs=[dict(id="calendar-sim",revision=1,symbol="*",source="AGENDA",kind="coverage",
               text="Agenda sintética",numbers={},event_at=t,published=t,received=t,
               available=t,expires=(now+timedelta(hours=1)).isoformat())]
    rows=[]
    for symbol in sorted({s.symbol for s in signals}):
        for day in window(window(now.date())[-2]):
            ts=close(day).isoformat()
            rows.append(dict(row=len(rows)+1,asset_id="SIM-"+symbol,symbol=symbol,
                             session=day.isoformat(),status="active",open=20,low=19,high=21,
                             close=20,bid=19.99,ask=20.01,volume=3000000,market_cap=3e9,
                             adjusted_close=20,split=1,dividend=0,event_at=ts,
                             published_at=ts,received_at=ts,available_at=ts))
    return rows,docs
