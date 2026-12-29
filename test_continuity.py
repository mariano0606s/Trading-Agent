import sqlite3
from contextlib import closing
import pytest
from paper_supervisor import Supervisor,restore
from test_paper_execution import desk
from test_paper_broker import FILL
from test_paper_execution import S,T


def test_r01_restore_cannot_undo_halt(tmp_path):
    e=desk(tmp_path)
    s=Supervisor(e)
    backup=s.backup(tmp_path/"backup")
    s.restrict(T+1,"halt","incidente")
    recovered=restore(backup,tmp_path/"second.db",e.broker,T+2)
    assert recovered.check(T+3)=="HALTED"
    with pytest.raises(ValueError):
        recovered.executor.prepare(S,1,T+4)
    assert not recovered.executor.cap.snapshot()["orders"]
    assert not e.broker.statement()["orders"]


def test_r03_order_after_backup(tmp_path):
    e=desk(tmp_path)
    backup=Supervisor(e).backup(tmp_path/"backup")
    e.prepare(S,5,T)
    e.submit(S,5,T+1,T+1)
    e.broker.event("fill",**FILL)
    s=restore(backup,tmp_path/"second.db",e.broker,T+2)
    for ts in (T+3,T+4):
        assert s.check(ts)=="RECOVERY"
        assert s.executor.cap.snapshot()["positions"]["AAA"]["qty"]==2
        assert s.executor.cap.snapshot()["orders"]["a"]["qty"]==3
    s.resume(T+5,"validación simulada")
    assert s.check(T+6)=="PAPER"
    with pytest.raises(ValueError):
        Supervisor(e).check(T+7)


@pytest.mark.parametrize("fault",["missing","gap","foreign"])
def test_evidence_required(tmp_path,fault):
    e=desk(tmp_path)
    backup=Supervisor(e).backup(tmp_path/"backup")
    Supervisor(e).restrict(T+1,"halt","control")
    Supervisor(e).check(T+2)
    if fault=="missing":
        e.cap.journal.rename(tmp_path/"offline.db")
    else:
        with closing(sqlite3.connect(e.cap.journal)) as db,db:
            if fault=="gap":
                db.execute("DELETE FROM records WHERE seq=2")
            else:
                db.execute("UPDATE head SET identity='otra'")
    with pytest.raises(ValueError):
        restore(backup,tmp_path/"restored.db",e.broker,T+3)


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
            e.prepare(S,5,T)
    assert before==e.cap.snapshot()
    assert e.prepare(S,5,T)["qty"]==5


@pytest.mark.parametrize("after",[False,True])
@pytest.mark.parametrize("sql",["INSERT INTO events","UPDATE account","INSERT INTO durable.records",
                                "UPDATE main.checkpoint","UPDATE durable.head"])
def test_halt_write_boundaries(tmp_path,monkeypatch,after,sql):
    e=desk(tmp_path)
    sup=Supervisor(e)
    backup=sup.backup(tmp_path/"copy")
    connect=sqlite3.connect

    class Interrupted(sqlite3.Connection):
        def execute(self,statement,*args):
            if not statement.startswith(sql):
                return super().execute(statement,*args)
            if after:
                super().execute(statement,*args)
            raise sqlite3.OperationalError("interrupted")

    with monkeypatch.context() as m:
        m.setattr(sqlite3,"connect",lambda path,**kw: connect(path,factory=Interrupted,**kw))
        with pytest.raises(sqlite3.OperationalError,match="interrupted"):
            sup.restrict(T+1,"halt","interrupción")
    # Una transacción sin confirmar debe quedar completamente revertida.
    assert not e.snapshot()["halt"]
    sup.restrict(T+2,"halt","reintento confirmado")
    recovered=restore(backup,tmp_path/"restored.db",e.broker,T+3)
    assert recovered.check(T+4)=="HALTED"
    assert len([a for a in recovered.executor.snapshot()["alerts"] if a.get("level")=="halt"])==1
