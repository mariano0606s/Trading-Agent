"""Estado del libro y sus alertas en modo de solo lectura."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from ledger import balances


def status(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        b=json.loads(db.execute("SELECT state FROM account").fetchone()[0])
        seq=db.execute("SELECT seq FROM checkpoint").fetchone()[0]
        row=db.execute("SELECT ts,detail FROM events WHERE action='health' ORDER BY seq DESC LIMIT 1").fetchone()
    p=b["paper"]
    return dict(asof=b["clock"],checkpoint=seq,profile=b["profile"],mode=b["mode"],
                last_check=None if not row else dict(ts=row[0],**json.loads(row[1])),
                halt=p["halt"],pause=p["pause"],recovery=p["recovery"],review=p.get("review",False),
                heartbeat=p.get("heartbeat"),alerts=p["alerts"],balances=balances(b),
                positions=b["positions"],orders=b["orders"],
                tickets={k:t["state"] for k,t in p["tickets"].items()},
                live_authorized=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("ledger",type=Path)
    print(json.dumps(status(parser.parse_args().ledger),indent=2,ensure_ascii=False))
