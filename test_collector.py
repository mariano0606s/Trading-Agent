import sqlite3
import polars as pl
import pytest
from collector import collect, COLUMNS


@pytest.mark.parametrize("ext", ["csv", "parquet"])
def test_import(tmp_path, ext):
    path = tmp_path / ("input." + ext)
    frame = pl.DataFrame({c: ["1"] for c in COLUMNS})
    getattr(frame, "write_" + ext)(path)
    root = tmp_path / "data"
    digest, rows = collect(path, root, "test")
    assert (digest, rows) == collect(path, root, "test")
    assert rows[0]["row"] == 1
    with sqlite3.connect(root / "audit.sqlite") as db:
        assert db.execute("SELECT count(*) FROM imports").fetchone() == (1,)
    original = root / "original" / (digest + "." + ext)
    assert original.read_bytes() == path.read_bytes()
    original.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="alterado"):
        collect(path, root, "test")
