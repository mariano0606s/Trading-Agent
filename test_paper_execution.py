import sqlite3
import pytest
from paper_broker import PaperBroker
from paper_execution import Executor
from test_reservations import account
from dataclasses import replace
from paper_sample import inputs
from test_portfolio import S as original

T=1710165600
S=replace(original,at=T,expires=T+300)


def desk(tmp_path,seal=True):
    e=Executor(account(tmp_path),PaperBroker(tmp_path/"broker.db",1000000),["P-L"],T)
    if seal:
        e.seal_cycle([S],*inputs([S]),T)
    return e


def test_t11(tmp_path):
    e = desk(tmp_path)
    order = e.prepare(S,5,T)
    assert e.submit(S,5,T+1,T,timeout=True)=="UNKNOWN"
    assert e.cap.snapshot()["orders"]["a"]==order
    with pytest.raises(ValueError):
        e.submit(S,5,T+2,T+2)
    assert e.broker.statement()["revision"]==1


def test_t16_t22(tmp_path):
    from dataclasses import replace
    e = desk(tmp_path)
    with pytest.raises(ValueError):
        e.prepare(replace(S,strategy="B-L"),5,T)
    e.prepare(S,5,T)
    for ts,quote in [(T+6,T),(T+6,T+7),(T+30,T+30)]:
        with pytest.raises(ValueError):
            e.submit(S,5,ts,quote)
    assert not e.broker.statement()["orders"]


def test_t26(tmp_path,monkeypatch):
    e = desk(tmp_path)
    e.prepare(S,5,T)
    def fail(*args):
        raise sqlite3.OperationalError("disco")
    monkeypatch.setattr(e.cap,"log",fail)
    with pytest.raises(sqlite3.OperationalError):
        e.submit(S,5,T+1,T+1)
    assert not e.broker.statement()["orders"] and not e.snapshot()["tickets"]
