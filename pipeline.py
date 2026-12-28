import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3
import tomllib

import polars as pl

from collector import collect
from demo import generate, CUTOFF
from market import utc, close, NY, LIMA
from scanner import scan
from validator import validate

BASE = Path(__file__).resolve().parent


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)


def execute(path, root, source, cutoff, config=BASE / "config.toml", synthetic=False):
    cfg = tomllib.loads(config.read_text(encoding="utf-8"))
    for name in ("min_price", "min_cap", "min_dollar_volume", "max_spread", "max_age_minutes"):
        value = cfg.get(name)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Umbral inválido: {name}")
    day = cutoff.astimezone(NY).date()
    if cutoff < close(day):
        raise ValueError("La instantánea diaria requiere un corte al cierre o posterior")
    digest, rows = collect(path, root, source)
    code = {p.name: sha256(p.read_bytes()).hexdigest() for p in
            [*BASE.glob("*.py"), BASE / "requirements.txt"] if not p.name.startswith("test_")}
    manifest = dict(input_sha256=digest, source=source, synthetic=synthetic,
                    cutoff=cutoff.isoformat(), lima=cutoff.astimezone(LIMA).isoformat(),
                    calendar="XNYS", config=cfg, code=code)
    key = sha256(encode(manifest).encode()).hexdigest()
    out = root / "runs" / key
    out.mkdir(parents=True, exist_ok=True)
    valid, rejected = validate(rows, cutoff, cfg["max_age_minutes"])
    decisions = scan(valid, rejected, day, cfg)
    reasons = Counter(reason for d in decisions for reason in d["reasons"])
    summary = dict(records=len(rows), valid=len(valid), quarantined=len(rejected),
                   assets=len(decisions), candidates=sum(d["accepted"] for d in decisions),
                   discarded=sum(not d["accepted"] for d in decisions), reasons=dict(reasons),
                   quality=dict(Counter(r["reason"] for r in rejected)))
    frame = pl.from_dicts(valid, infer_schema_length=None) if valid else pl.DataFrame(
        schema={k:pl.String for k in rows[0]})
    frame.write_parquet(out / "normalized.parquet")
    report = encode(dict(manifest=manifest, summary=summary, decisions=decisions))
    with sqlite3.connect(root / "audit.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, report TEXT)")
        db.execute("INSERT OR IGNORE INTO runs VALUES(?,?)", (key, report))
        if db.execute("SELECT report FROM runs WHERE id=?", (key,)).fetchone()[0] != report:
            raise RuntimeError("Resultados inconsistentes para la misma ejecución")
    (out / "quarantine.json").write_text(encode(rejected), encoding="utf-8")
    (out / "report.json").write_text(report, encoding="utf-8")
    return out, summary


def main():
    parser = argparse.ArgumentParser(description="Escáner histórico al cierre XNYS")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--input", type=Path)
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--source")
    parser.add_argument("--synthetic", action="store_true", help="Entrada de prueba externa")
    parser.add_argument("--cutoff")
    parser.add_argument("--config", type=Path, default=BASE / "config.toml")
    args = parser.parse_args()
    if args.demo:
        args.input = args.root / "demo" / "synthetic.csv"
        args.source, args.cutoff = "synthetic-v1", CUTOFF
        generate(args.input)
    elif not args.source or not args.cutoff:
        parser.error("Se requieren --source y --cutoff para históricos")
    out, summary = execute(args.input, args.root, args.source, utc(args.cutoff),
                           args.config, args.demo or args.synthetic)
    print(encode(summary))
    print(out / "report.json")


if __name__ == "__main__":
    main()
