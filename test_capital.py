from contextlib import closing
from dataclasses import replace
import json
import sqlite3

import pytest

from capital import run
from capital_risk import monitor
from ledger import balances,new_book
from portfolio import quote
from test_portfolio import S
from test_reservations import account


def test_missing_loan_fee():
    with pytest.raises(ValueError,match="loan_cost"):
        replace(S,strategy="P-S",stop=10500,borrow=100,borrow_until=1200)


@pytest.mark.parametrize("profile",["CASH","BORROW_SIM"])
def test_joint(tmp_path,profile):
    path = run(tmp_path,profile)
    raw = path.read_bytes()
    assert run(tmp_path,profile).read_bytes()==raw
    r = json.loads(raw)
    d = r["decisions"]
    assert d["B-L"]["reason"]=="lower_rank"
    assert d["x"]["reason"]==d["y"]["reason"]=="conflict"
    assert d["CHIP"]["limit"]=="correlation"
    assert d["short"]["qty"] == (9 if profile=="BORROW_SIM" else 0)
    stages = r["stages"]
    opened = stages["opened"]
    assert len(opened["symbols"])==6
    assert stages["reserved"]["free"]==opened["free"]
    assert opened["nav"]==1000000-sum(o.get("fees",0) for o in d.values())
    assert [stages[f"adverse_{n}bp"]["mode"] for n in (400,1600,3000)] == [
        "PAUSED","REDUCE_ONLY","HALTED"]
    with closing(sqlite3.connect(path.parent/"capital.sqlite")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert db.execute("SELECT count(*) FROM events WHERE action='fill'").fetchone()==(6,)


@pytest.mark.parametrize("reverse",[False,True])
def test_fees_and_fill_order(tmp_path,reverse):
    c = account(tmp_path)
    signals = [S,replace(S,intent="b",symbol="BBB")]
    results = c.cycle(signals,1000)
    assert [r["qty"] for r in results.values()]==[9,9]
    free = balances(c.snapshot())["free"]
    for s in signals[::(-1 if reverse else 1)]:
        assert c.fill(s,9,1001)=="filled"
    assert balances(c.snapshot())["free"]==free


@pytest.mark.parametrize("qty,mode",[(61,"PAUSED"),(101,"REDUCE_ONLY")])
def test_t23_projected(qty,mode):
    b = new_book(1000000)
    b["orders"]["pending"]=quote(S,qty)
    assert monitor(b)==mode


def test_loss_blocks_previously_approved(tmp_path):
    c = account(tmp_path)
    c.reserve(S,1000,5)
    c.fill(S,5,1001)
    other = replace(S,intent="b",symbol="BBB")
    assert c.reserve(other,1002,5)["qty"]==5
    c.move("mark",1003,"AAA",7000)
    assert c.fill(other,5,1004)=="PAUSED"
    assert not c.snapshot()["orders"]
    assert set(c.snapshot()["positions"])=={"AAA"}
