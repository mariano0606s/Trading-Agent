from datetime import date
import polars as pl

from market import close, window
from collector import archive

CUTOFF = "2024-03-11T20:10:00Z"


def generate(path):
    rows = []
    for i in range(60):
        for j, day in enumerate(window(date(2024, 3, 11))):
            ts = close(day).isoformat()
            row = dict(asset_id=f"ID{i:03}", symbol=f"SIM{i:03}", session=str(day),
                       status="active", open=25, high=26, low=24, close=25,
                       bid=24.99, ask=25.01, market_cap=3_000_000_000,
                       volume=1_000_000 if i % 6 == 1 else 3_000_000,
                       split=1, dividend=0, adjusted_close=25, event_at=ts,
                       published_at=ts, received_at=ts, available_at=ts)
            if j == 20:
                changes = [{}, {}, {"market_cap":100_000_000}, {"ask":25.10},
                           {"status":"suspended"}, {"close":None}]
                row.update(changes[i % 6])
            rows.append(row)
    archive(path, pl.DataFrame(rows).write_csv().encode())
