import sqlite3
import pytest
from paper_execution import Executor
from paper_supervisor import Supervisor,restore
from reconcile import reconcile
from test_reconcile import start
from test_paper_execution import desk
from test_paper_broker import FILL
from test_paper_execution import S,T


def test_switches(tmp_path):
    e = start(tmp_path)
    e.broker.event("fill",**FILL)
    s = Supervisor(e)
    assert s.check(T+2)=="PAPER"
    s.restrict(T+3,"pause","revisión")
    with pytest.raises(ValueError):
        e.prepare(S,1,T+3)
    assert e.protect("stop","AAA",1,T+4)=="ACKNOWLEDGED"
    s.restrict(T+5,"halt","incidente")
    e = Executor(e.cap,e.broker,e.approved,T+6)
    s = Supervisor(e)
    assert s.check(T+6)=="HALTED"
    with pytest.raises(ValueError):
        e.protect("second","AAA",1,T+7)
    assert e.snapshot()["tickets"]["stop"]["state"]=="ACKNOWLEDGED"
    e.broker.connected=False
    with pytest.raises(ValueError):
        s.resume(T+8,"revisado")
    e.broker.connected=True
    s.marks(T+9,T+9,{"AAA":9900})
    s.resume(T+9,"conciliado y autorizado en simulación")
    assert s.check(T+10)=="PAPER"


def test_t30(tmp_path):
    e = start(tmp_path)
    backup = Supervisor(e).backup(tmp_path/"backup")
    e.broker.event("fill",**FILL)
    e.broker.event("fee",execution="f1",cents=50)
    s = restore(backup,tmp_path/"recovered.db",e.broker,T+2)
    assert s.check(T+3)=="RECOVERY"
    s.resume(T+3,"verificación tras restauración")
    assert s.check(T+3)=="PAPER"
    assert s.executor.cap.snapshot()["settled"]==980150
    assert s.executor.snapshot()["tickets"]["a"]["filled"]==2
    (backup/"ledger.sqlite").write_bytes(b"bad")
    with pytest.raises(ValueError,match="alterada"):
        restore(backup,tmp_path/"another.db",e.broker,T+4)


def test_db_failure_after_acceptance(tmp_path,monkeypatch):
    e = desk(tmp_path)
    e.prepare(S,5,T)
    original = e.cap.log
    def fail(db,b,action,detail):
        if action=="ACKNOWLEDGED":
            raise sqlite3.OperationalError("interrupción")
        original(db,b,action,detail)
    monkeypatch.setattr(e.cap,"log",fail)
    with pytest.raises(sqlite3.OperationalError):
        e.submit(S,5,T+1,T+1)
    assert e.snapshot()["tickets"]["a"]["state"]=="SUBMITTING"
    e = Executor(e.cap,e.broker,e.approved,T+2)
    assert reconcile(e,T+3)
    assert e.snapshot()["tickets"]["a"]["state"]=="ACKNOWLEDGED"
    assert e.broker.statement()["revision"]==1


def test_stale_data_and_unrealized_loss(tmp_path):
    e = start(tmp_path)
    e.broker.event("fill",**(FILL|{"qty":5}))
    s = Supervisor(e)
    assert s.check(T+2)=="PAPER"
    assert s.marks(T+10,T+2,{"AAA":9900})=="PAUSED_ENTRIES"
    with pytest.raises(ValueError):
        s.resume(T+10,"sin fuente válida")
    s.marks(T+11,T+11,{"AAA":9900})
    s.resume(T+12,"fuente verificada")
    assert s.marks(T+13,T+13,{"AAA":7000})=="PAUSED_ENTRIES"
    assert e.cap.snapshot()["positions"]["AAA"]["mark"]==7000
    with pytest.raises(ValueError):
        s.resume(T+14,"no se puede ignorar riesgo")


def test_disconnected_cancel(tmp_path):
    e = start(tmp_path)
    e.broker.connected=False
    e.cancel("a",T+2)
    assert e.snapshot()["recovery"]
    assert e.cap.snapshot()["orders"]["a"]["qty"]==5
    e.broker.connected=True
    assert reconcile(e,T+3)
    assert e.snapshot()["tickets"]["a"]["state"]=="ACKNOWLEDGED"
