import pytest
from ledger import (new_book, balances, flow, unit_value, enter, request_exit,
                    confirm_exit, settle)

ORDER = dict(symbol="A",side=1,qty=10,price=10000,fees=120)


def test_t01_t02_t04():
    b = new_book(105000)
    with pytest.raises(ValueError):
        enter(b,ORDER|{"qty":11})
    with pytest.raises(ValueError):
        enter(b,ORDER|{"side":-1})
    with pytest.raises(ValueError):
        request_exit(b,"A")
    enter(b,ORDER)
    original = balances(b)
    request_exit(b,"A")
    assert balances(b) == original
    with pytest.raises(ValueError):
        request_exit(b,"A")
    confirm_exit(b,"A",10100,"s1")
    assert balances(b)["pending"] == 101000
    with pytest.raises(ValueError):
        enter(b,ORDER)
    settle(b,"s1")
    assert balances(b)["free"] == 105880
    with pytest.raises(KeyError):
        settle(b,"s1")


def test_short_collateral():
    b = new_book(1000000,"BORROW_SIM")
    enter(b,ORDER|{"side":-1})
    assert balances(b)["free"] == 899880
    b["positions"]["A"]["mark"] = 10500
    assert balances(b)["nav"] == 994880
    request_exit(b,"A")
    confirm_exit(b,"A",10500,"cover")
    assert balances(b)["free"] == 994880


def test_t25():
    b = new_book(1000000)
    enter(b,ORDER)
    value = unit_value(b)
    flow(b,50000)
    flow(b,-10000)
    assert unit_value(b) == value
    assert balances(b)["nav"] == 1039880
