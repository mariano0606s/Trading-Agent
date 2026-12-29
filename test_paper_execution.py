import sqlite3
import pytest
from paper_broker import PaperBroker
from paper_execution import Executor
from test_reservations import account
from test_portfolio import S


def desk(tmp_path):
    return Executor(account(tmp_path),PaperBroker(tmp_path/"broker.db",1000000),["P-L"],1000)


def test_t11(tmp_path):
    e = desk(tmp_path)
    order = e.prepare(S,5,1000)
    assert e.submit(S,5,1001,1000,timeout=True)=="UNKNOWN"
    assert e.cap.snapshot()["orders"]["a"]==order
    with pytest.raises(ValueError):
        e.submit(S,5,1002,1002)
    assert e.broker.statement()["revision"]==1


def test_t16_t22(tmp_path):
    from dataclasses import replace
    e = desk(tmp_path)
    with pytest.raises(ValueError):
        e.prepare(replace(S,strategy="B-L"),5,1000)
    e.prepare(S,5,1000)
    for ts,quote in [(1006,1000),(1006,1007),(1030,1030)]:
        with pytest.raises(ValueError):
            e.submit(S,5,ts,quote)
    assert not e.broker.statement()["orders"]


def test_t26(tmp_path,monkeypatch):
    e = desk(tmp_path)
    e.prepare(S,5,1000)
    def fail(*args):
        raise sqlite3.OperationalError("disco")
    monkeypatch.setattr(e.cap,"log",fail)
    with pytest.raises(sqlite3.OperationalError):
        e.submit(S,5,1001,1001)
    assert not e.broker.statement()["orders"] and not e.snapshot()["tickets"]
