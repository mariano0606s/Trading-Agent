from contextlib import closing
from hashlib import sha256
import sqlite3
import pytest
from intelligence import run,demo,strict_json,encode


@pytest.mark.parametrize("profile",["CASH","BORROW_SIM"])
def test_repeat(tmp_path,profile):
    raw=demo()
    path=run(raw,tmp_path,profile)
    report=strict_json(path.read_bytes())
    assert len(report["files"])==19
    assert not report["manifest"]["live_authorized"]
    for name,digest in report["files"].items():
        assert sha256((path.parent/name).read_bytes()).hexdigest()==digest
    original=tmp_path/"original"/(report["manifest"]["source"]+".json")
    other=run(original.read_bytes(),tmp_path/"copy",profile)
    assert path.read_bytes()==other.read_bytes()
    if profile=="CASH":
        for variant,stats in report["comparison"].items():
            if variant.endswith("-S"):
                assert not any(x["count"] for x in stats["arms"].values())


def test_failures_logged(tmp_path):
    for raw in (b"{}", b'{"foo":NaN}',encode(strict_json(demo())|{"order":"BUY"})):
        with pytest.raises(ValueError):
            run(raw,tmp_path,"CASH")
    with closing(sqlite3.connect(tmp_path/"trials.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM trials WHERE status='FAILED'").fetchone()==(3,)
