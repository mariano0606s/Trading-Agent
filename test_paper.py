from contextlib import closing
import json
import sqlite3
import pytest
from paper import run


@pytest.mark.parametrize("profile",["CASH","BORROW_SIM"])
def test_paper_replay(tmp_path,profile):
    path = run(tmp_path/"first",profile)
    assert path.read_bytes()==run(tmp_path/"second",profile).read_bytes()
    report = json.loads(path.read_bytes())
    stages = {s["stage"]:s for s in report["trace"]}
    assert stages["timeout"]["recovery"]
    assert stages["timeout"]["balances"]["reserved"]==stages["reserved"]["balances"]["reserved"]
    assert stages["cancel_pending"]["balances"]["reserved"]>0
    assert stages["cancelled"]["balances"]["reserved"]==0
    assert list(stages["protected"]["positions"].values())==[3 if profile=="CASH" else -3]
    assert not stages["restored_exit"]["positions"]
    assert stages["restored_exit"]["paused"] and stages["halted"]["halted"]
    assert stages["settled"]["balances"]["free"]==report["statement"]["cash"]
    assert len(report["statement"]["executions"])==3
    assert len(report["statement"]["orders"])==2
    with closing(sqlite3.connect(path.parent/"restored.sqlite")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert db.execute("SELECT count(*) FROM events").fetchone()==(len(report["events"]),)
    with closing(sqlite3.connect(path.parent/"market.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM journal").fetchone()==(report["statement"]["revision"],)
