from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import pytest
from reservations import Capital
from ledger import balances
from test_portfolio import S


def account(tmp_path):
    return Capital(tmp_path/"sim.db",1000000,"CASH",{"AAA":"a","BBB":"b"})


def test_t03_concurrent(tmp_path):
    c = account(tmp_path)
    c.reserve(S,1000,10)
    c.fill(S,10,1001)
    c.move("request_exit",1002,"AAA")
    c.move("confirm_exit",1003,"AAA",350000,"later")
    # Patrimonio 43.998,80 USD, saldo liquidado 8.998,80 USD.
    # Tras el mínimo de 20 % solo cabe una de dos acciones de USD 100.
    signals = [replace(S,intent=x,symbol=x) for x in ("AAA","BBB")]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda x:c.reserve(x,1004,1),signals))
    assert sorted(x["qty"] for x in results)==[0,1]
    assert balances(account(tmp_path).snapshot())["reserved"] == 10102


def test_t10_expiry_and_replay(tmp_path):
    c = account(tmp_path)
    q = c.reserve(S,1000)
    assert q["qty"]==10
    assert c.reserve(S,1000)["reason"]=="duplicate"
    with pytest.raises(ValueError,match="modificados"):
        c.fill(replace(S,stop=9900),10,1001)
    with pytest.raises(ValueError):
        c.fill(S,9,1001)
    assert c.snapshot()["orders"]["a"]==q
    assert c.fill(S,10,1030)=="expired"
    assert balances(c.snapshot())["reserved"]==0
    assert c.reserve(replace(S,intent="new"),1031)["qty"]==10


def test_protective_priority(tmp_path):
    c = account(tmp_path)
    c.reserve(S,1000,5)
    assert c.fill(S,5,1001)=="filled"
    result = c.cycle([replace(S,intent="again")],1002,["AAA"])
    assert result["again"]["reason"]=="occupied"
    assert c.move("mark",1003,"AAA",7000)=="PAUSED"
    assert c.reserve(replace(S,intent="b",symbol="BBB"),1004)["reason"]=="PAUSED"
