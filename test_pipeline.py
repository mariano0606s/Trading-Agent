import json
import sqlite3
import polars as pl
import pytest

from demo import generate, CUTOFF
from market import utc
from pipeline import execute


def test_replay(tmp_path):
    path = tmp_path / "demo.csv"
    generate(path)
    args = (path, tmp_path, "demo", utc(CUTOFF))
    out, summary = execute(*args, synthetic=True)
    first = (out / "report.json").read_bytes()
    assert (out, summary) == execute(*args, synthetic=True)
    assert first == (out / "report.json").read_bytes()
    assert summary["assets"] == 60 and summary["candidates"] == 10
    assert summary["quarantined"] == 10 and summary["discarded"] == 50
    assert pl.read_parquet(out / "normalized.parquet").height == 1250
    assert json.loads(first)["decisions"][0]["rows"] == list(range(1,22))
    with sqlite3.connect(tmp_path / "audit.sqlite") as db:
        assert db.execute("SELECT count(*) FROM runs").fetchone() == (1,)
    parquet = tmp_path / "input.parquet"
    pl.read_csv(path).write_parquet(parquet)
    other, stats = execute(parquet, *args[1:], synthetic=True)
    assert stats == summary and other != out
    assert json.loads((other / "report.json").read_bytes())["decisions"] == json.loads(first)["decisions"]


def test_all_rejected(tmp_path):
    path = tmp_path / "demo.csv"
    generate(path)
    with pytest.raises(ValueError):
        execute(path, tmp_path, "demo", utc("2024-03-11T19:45Z"), synthetic=True)
    out, summary = execute(path, tmp_path, "demo", utc("2024-03-11T22:00Z"), synthetic=True)
    assert summary["candidates"] == 0 and summary["discarded"] == 60
    assert all(d["reasons"] for d in json.loads((out / "report.json").read_bytes())["decisions"])
