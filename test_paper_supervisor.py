import sqlite3
import pytest
from paper_execution import Executor
from paper_supervisor import Supervisor,restore
from reconcile import reconcile
from test_reconcile import start
from test_paper_execution import desk
from test_paper_broker import FILL
from test_portfolio import S


def test_switches(tmp_path):
    e = start(tmp_path)
    e.broker.event("fill",**FILL)
    s = Supervisor(e)
    assert s.check(1002)=="PAPER"
    s.restrict(1003,"pause","revisión")
    with pytest.raises(ValueError):
        e.prepare(S,1,1003)
    assert e.protect("stop","AAA",1,1004)=="ACKNOWLEDGED"
    s.restrict(1005,"halt","incidente")
    e = Executor(e.cap,e.broker,e.approved,1006)
    s = Supervisor(e)
    assert s.check(1006)=="HALTED"
    with pytest.raises(ValueError):
        e.protect("second","AAA",1,1007)
    assert e.snapshot()["tickets"]["stop"]["state"]=="ACKNOWLEDGED"
    e.broker.connected=False
    with pytest.raises(ValueError):
        s.resume(1008,"revisado")
    e.broker.connected=True
    s.resume(1009,"conciliado y autorizado en simulación")
    assert s.check(1010)=="PAPER"


def test_t30(tmp_path):
    e = start(tmp_path)
    backup = Supervisor(e).backup(tmp_path/"backup")
    e.broker.event("fill",**FILL)
    e.broker.event("fee",execution="f1",cents=50)
    s = restore(backup,tmp_path/"recovered.db",e.broker,1002)
    assert s.check(1003)=="RECOVERY"
    s.resume(1003,"verificación tras restauración")
    assert s.check(1003)=="PAPER"
    assert s.executor.cap.snapshot()["settled"]==980150
    assert s.executor.snapshot()["tickets"]["a"]["filled"]==2
    (backup/"ledger.sqlite").write_bytes(b"bad")
    with pytest.raises(ValueError,match="alterada"):
        restore(backup,tmp_path/"another.db",e.broker,1004)


def test_db_failure_after_acceptance(tmp_path,monkeypatch):
    e = desk(tmp_path)
    e.prepare(S,5,1000)
    original = e.cap.log
    def fail(db,b,action,detail):
        if action=="ACKNOWLEDGED":
            raise sqlite3.OperationalError("interrupción")
        original(db,b,action,detail)
    monkeypatch.setattr(e.cap,"log",fail)
    with pytest.raises(sqlite3.OperationalError):
        e.submit(S,5,1001,1001)
    assert e.snapshot()["tickets"]["a"]["state"]=="SUBMITTING"
    e = Executor(e.cap,e.broker,e.approved,1002)
    assert reconcile(e,1003)
    assert e.snapshot()["tickets"]["a"]["state"]=="ACKNOWLEDGED"
    assert e.broker.statement()["revision"]==1


def test_stale_data_and_unrealized_loss(tmp_path):
    e = start(tmp_path)
    e.broker.event("fill",**(FILL|{"qty":5}))
    s = Supervisor(e)
    assert s.check(1002)=="PAPER"
    assert s.marks(1010,1002,{"AAA":9900})=="PAUSED_ENTRIES"
    with pytest.raises(ValueError):
        s.resume(1010,"sin fuente válida")
    s.marks(1011,1011,{"AAA":9900})
    s.resume(1012,"fuente verificada")
    assert s.marks(1013,1013,{"AAA":7000})=="PAUSED_ENTRIES"
    assert e.cap.snapshot()["positions"]["AAA"]["mark"]==7000
    with pytest.raises(ValueError):
        s.resume(1014,"no se puede ignorar riesgo")


def test_disconnected_cancel(tmp_path):
    e = start(tmp_path)
    e.broker.connected=False
    e.cancel("a",1002)
    assert e.snapshot()["recovery"]
    assert e.cap.snapshot()["orders"]["a"]["qty"]==5
    e.broker.connected=True
    assert reconcile(e,1003)
    assert e.snapshot()["tickets"]["a"]["state"]=="ACKNOWLEDGED"
