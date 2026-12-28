import json
import sqlite3
import pytest
from lab import run, generate, Protocol


def test_replay_original(tmp_path):
    source = tmp_path/"bars.csv"
    cutoff = generate(source)
    p = Protocol("SIM","SPY_SIM")
    args = (tmp_path,"synthetic-v1",cutoff,p,True)
    path = run(source,*args)
    payload = path.read_bytes()
    report = json.loads(payload)
    assert report["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert len(report["ledger"]) == 40
    assert report["live_authorized"] is False
    original = tmp_path/"original"/(report["manifest"]["original"]+".csv")
    assert run(original,*args).read_bytes() == payload
    with sqlite3.connect(tmp_path/"lab.sqlite") as db:
        assert db.execute("SELECT count(*),count(distinct report_sha256) FROM evaluations").fetchone() == (2,1)
    original.write_bytes(b"test")
    with pytest.raises(ValueError,match="alterado"):
        run(source,*args)
