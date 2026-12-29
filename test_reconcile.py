from dataclasses import replace
import pytest
from ledger import balances
from paper_execution import Executor
from reconcile import reconcile
from test_paper_broker import FILL
from test_paper_execution import desk
from test_portfolio import S


def start(tmp_path, timeout=False):
    e = desk(tmp_path)
    e.prepare(S,5,1000)
    e.submit(S,5,1001,1000,timeout)
    return e


def test_t11_t12_t13(tmp_path):
    e = start(tmp_path,True)
    e.broker.event("fill",**FILL)
    assert reconcile(e,1002)
    b = e.cap.snapshot()
    assert b["positions"]["AAA"]["qty"]==2 and b["orders"]["a"]["qty"]==3
    assert e.snapshot()["tickets"]["a"]["state"]=="PARTIALLY_FILLED"
    assert reconcile(e,1002) and e.cap.snapshot()==b
    e.cancel("a",1003)
    e.broker.event("fill",**(FILL|dict(execution="f2",qty=1)))
    assert reconcile(e,1004)
    assert e.cap.snapshot()["orders"]["a"]["qty"]==2
    e.broker.event("confirm",intent="a")
    e.broker.event("correct",**(FILL|dict(price=9800,version=2)))
    e.broker.event("fee",execution="f1",cents=50)
    assert reconcile(e,1005)
    b = e.cap.snapshot()
    assert not b["orders"] and b["positions"]["AAA"]["qty"]==3
    assert b["settled"]==1000000-19600-9900-50


def test_t14_and_settlement(tmp_path):
    e = start(tmp_path)
    e.broker.event("fill",**FILL)
    assert reconcile(e,1002)
    e.protect("stop","AAA",2,1003)
    with pytest.raises(ValueError):
        e.protect("target","AAA",1,1004)
    e.broker.event("fill",intent="stop",execution="exit",qty=2,price=9500,version=1)
    assert reconcile(e,1005)
    b=e.cap.snapshot()
    assert not b["positions"] and balances(b)["pending"]==19000
    e.broker.event("settle",execution="exit")
    assert reconcile(e,1006)
    assert e.cap.snapshot()["settled"]==999200


def test_t17_t18(tmp_path):
    e = start(tmp_path)
    e.broker.connected = False
    assert not reconcile(e,1002)
    assert e.cap.snapshot()["orders"]["a"]["qty"]==5
    e.broker.connected = True
    e = Executor(e.cap,e.broker,e.approved,1003)
    with pytest.raises(ValueError):
        e.prepare(replace(S,intent="b",symbol="BBB"),2,1004)
    assert reconcile(e,1005)
    assert e.prepare(replace(S,intent="b",symbol="BBB"),2,1006)["qty"]==2


def test_external_order(tmp_path):
    e = start(tmp_path)
    manual = e.broker.statement()["orders"]["a"]["ticket"]|{"intent":"manual"}
    e.broker.submit(manual)
    assert not reconcile(e,1002)
    assert e.snapshot()["recovery"]
