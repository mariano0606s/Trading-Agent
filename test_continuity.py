import sqlite3
from contextlib import closing
import pytest
from paper_supervisor import Supervisor,restore
from test_paper_execution import desk
from test_paper_broker import FILL
from test_portfolio import S


def test_r01_restore_cannot_undo_halt(tmp_path):
    e=desk(tmp_path)
    s=Supervisor(e)
    backup=s.backup(tmp_path/"backup")
    s.restrict(1001,"halt","incidente")
    recovered=restore(backup,tmp_path/"second.db",e.broker,1002)
    assert recovered.check(1003)=="HALTED"
    with pytest.raises(ValueError):
        recovered.executor.prepare(S,1,1004)
    assert not recovered.executor.cap.snapshot()["orders"]
    assert not e.broker.statement()["orders"]


def test_r03_order_after_backup(tmp_path):
    e=desk(tmp_path)
    backup=Supervisor(e).backup(tmp_path/"backup")
    e.prepare(S,5,1000)
    e.submit(S,5,1001,1001)
    e.broker.event("fill",**FILL)
    s=restore(backup,tmp_path/"second.db",e.broker,1002)
    for ts in (1003,1004):
        assert s.check(ts)=="RECOVERY"
        assert s.executor.cap.snapshot()["positions"]["AAA"]["qty"]==2
        assert s.executor.cap.snapshot()["orders"]["a"]["qty"]==3
    s.resume(1005,"validación simulada")
    assert s.check(1006)=="PAPER"
    with pytest.raises(ValueError):
        Supervisor(e).check(1007)


@pytest.mark.parametrize("fault",["missing","gap","foreign"])
def test_evidence_required(tmp_path,fault):
    e=desk(tmp_path)
    backup=Supervisor(e).backup(tmp_path/"backup")
    Supervisor(e).restrict(1001,"halt","control")
    Supervisor(e).check(1002)
    if fault=="missing":
        e.cap.journal.rename(tmp_path/"offline.db")
    else:
        with closing(sqlite3.connect(e.cap.journal)) as db,db:
            if fault=="gap":
                db.execute("DELETE FROM records WHERE seq=2")
            else:
                db.execute("UPDATE head SET identity='otra'")
    with pytest.raises(ValueError):
        restore(backup,tmp_path/"restored.db",e.broker,1003)


def test_atomic_rollback(tmp_path,monkeypatch):
    import reservations
    e=desk(tmp_path)
    before=e.cap.snapshot()
    original=reservations.commit_record
    def crash(*args):
        original(*args)
        raise sqlite3.OperationalError("fallo antes del commit")
    with monkeypatch.context() as m:
        m.setattr(reservations,"commit_record",crash)
        with pytest.raises(sqlite3.OperationalError):
            e.prepare(S,5,1000)
    assert before==e.cap.snapshot()
    assert e.prepare(S,5,1000)["qty"]==5
