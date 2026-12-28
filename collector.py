"""01. Un archivo representa una instantánea histórica completa."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import sqlite3

import polars as pl

PRICES = "open high low close volume bid ask market_cap split dividend adjusted_close".split()
TIMES = "event_at published_at received_at available_at".split()
COLUMNS = ["asset_id", "symbol", "session", "status", *PRICES, *TIMES]


def archive(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as f:
            f.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError(f"Original alterado: {path}")


def collect(path, root, source):
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    ext = path.suffix.lower()
    if ext not in (".csv", ".parquet"):
        raise ValueError("Se requiere CSV o Parquet")
    archive(root / "original" / (digest + ext), raw)
    table = (pl.read_csv(BytesIO(raw), infer_schema=False) if ext == ".csv"
             else pl.read_parquet(BytesIO(raw)))
    missing = set(COLUMNS) - set(table.columns)
    if missing or table.is_empty():
        raise ValueError(f"Archivo vacío o faltan columnas: {sorted(missing)}")
    table = table.select(COLUMNS).cast(pl.String).with_row_index("row", offset=1)
    with sqlite3.connect(root / "audit.sqlite") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS imports(
            digest TEXT, source TEXT, filename TEXT, imported_at TEXT,
            rows INTEGER, PRIMARY KEY(digest, source))""")
        db.execute("INSERT OR IGNORE INTO imports VALUES(?,?,?,?,?)",
                   (digest, source, path.name, datetime.now(timezone.utc).isoformat(), table.height))
    return digest, table.to_dicts()
