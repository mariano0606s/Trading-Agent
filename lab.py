"""Ejecución y reproducción del laboratorio desde un original CSV o Parquet."""
import argparse
from dataclasses import asdict
from datetime import timedelta
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3
import polars as pl

from collector import archive, collect
from independent import verify
from market import calendar, close, utc
from protocol import Protocol, fingerprint, partitions
from quant import align, features
from research import research
from validator import validate

BASE = Path(__file__).resolve().parent


def generate(path):
    rows = []
    days = calendar(2024).sessions_in_range("2024-01-02","2024-12-31").date[:200]
    for i,d in enumerate(days):
        ts = close(d).isoformat()
        for j,symbol in enumerate(("SIM","SPY_SIM")):
            price = round(100+20*j+.03*i+3*math.sin(i/(3+2*j)),2)
            opening = round(price+.45*math.cos(i*1.3+j),2)
            rows.append(dict(asset_id=symbol,symbol=symbol,status="active",session=str(d),
                open=opening,high=price+1,low=price-1,close=price,adjusted_close=price,
                volume=1_000_000+i,market_cap=4_000_000_000,bid=price-.01,ask=price+.01,
                split=1,dividend=0,event_at=ts,published_at=ts,received_at=ts,available_at=ts))
    archive(path,pl.DataFrame(rows).write_csv().encode())
    return close(days[-1])+timedelta(minutes=10)


def load(path,root,source,cutoff,p):
    digest,raw = collect(path,root,source)
    selected = [r for r in raw if r["asset_id"] in (p.asset,p.benchmark)]
    good,bad = validate(selected,cutoff,60)
    if bad:
        raise ValueError(f"Serie rechazada por 02, fila {bad[0]['row']}: {bad[0]['reason']}")
    return digest,align(good,p)


def code_version():
    files = ["lab.py","collector.py","market.py","validator.py","quant.py","protocol.py",
             "research.py","independent.py","scanner.py","requirements.txt"]
    return fingerprint({f:(BASE/f).read_text(encoding="utf-8") for f in files})


def run(path,root,source,cutoff,p,synthetic=False):
    digest,pairs = load(path,root,source,cutoff,p)
    windows = partitions(len(pairs))
    start = windows["final"][0]
    dates = [str(x["session"]) for x,_ in pairs]
    # Identidad independiente del formato y del nombre del fichero.
    dataset = fingerprint([[str(r["session"]),r["asset_id"],r["open"],r["close"],
                            r["adjusted_close"],r["volume"]] for r,_ in pairs[start:]])
    manifest = dict(original=digest,source=source,cutoff=cutoff.isoformat(),synthetic=synthetic,
        dataset=dataset,protocol=asdict(p),windows=windows,code=code_version(),
        sessions=dates,calendar="XNYS",decision_minutes_after_close=10)
    db = root/"lab.sqlite"
    dev = pairs[:start]
    signals = features(dev)
    trial = research(db,manifest,dev,signals,p)
    original = root/"original"/(digest+path.suffix.lower())
    checked,replay = load(original,root,source,cutoff,p)
    if checked != digest or replay != pairs:
        raise ValueError("El original no coincide")
    if features(replay[:start]) != signals:
        raise ValueError("LOOK_AHEAD: el tramo final altera el entrenamiento")
    report = verify(db,trial,manifest,replay,None,p)
    submitted = features(replay)
    report["manifest"] = manifest
    out = root/"reports"/fingerprint(manifest)
    archive(out/"signals.json",json.dumps(submitted,sort_keys=True,allow_nan=False).encode())
    payload = json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()
    archive(out/"report.json",payload)
    with sqlite3.connect(db) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS evaluations(
          trial INTEGER PRIMARY KEY, report_sha256 TEXT, verdict TEXT)""")
        conn.execute("INSERT INTO evaluations VALUES(?,?,?)",
                     (trial,sha256(payload).hexdigest(),report["verdict"]))
    return out/"report.json"


def main():
    cli = argparse.ArgumentParser(description="Laboratorio diario sin conexión a bróker")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo",action="store_true")
    mode.add_argument("--input",type=Path)
    cli.add_argument("--root",type=Path,default=Path("data/lab"))
    for name in ("source","asset","benchmark","cutoff"):
        cli.add_argument("--"+name)
    cli.add_argument("--synthetic",action="store_true")
    args = cli.parse_args()
    if args.demo:
        args.input = args.root/"demo"/"control.csv"
        cutoff = generate(args.input)
        args.asset,args.benchmark,args.source = "SIM","SPY_SIM","synthetic-v1"
    else:
        if not all([args.source,args.asset,args.benchmark,args.cutoff]):
            cli.error("Faltan --source, --asset, --benchmark o --cutoff")
        cutoff = utc(args.cutoff)
    path = run(args.input,args.root,args.source,cutoff,Protocol(args.asset,args.benchmark),
               args.demo or args.synthetic)
    report = json.loads(path.read_bytes())
    print(report["verdict"],report["metrics"])
    print(path, sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
