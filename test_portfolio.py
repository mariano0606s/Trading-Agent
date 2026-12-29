from dataclasses import replace
import pytest
from portfolio import Signal,resolve,quote,proposed_size
from ledger import new_book

S = Signal("a","AAA","tech","P-L",10000,9700,100,1000,1300)
SHORT = replace(S,strategy="P-S",price=5000,stop=5200,borrow=10,borrow_until=1100,loan_cost=8)


def test_roadmap():
    b = new_book(1000000,"BORROW_SIM")
    assert proposed_size(b,S) == (15,10)
    assert quote(S,10)["risk"] == 3220
    assert proposed_size(b,SHORT) == (10,10)
    assert quote(SHORT,10)["risk"] == 2300
    assert proposed_size(b,replace(S,lot=3,liquidity=8))[1] == 6
    with pytest.raises(ValueError):
        replace(S,stop=S.price)


def test_priority():
    other = replace(S,intent="b",scores=(80,0,0,0,0))
    assert resolve([S,other])[0] == [S]
    assert resolve([S,other],baseline=True)[0] == [other]
    assert resolve([S,replace(SHORT,intent="x")]) == ([],{"a":"conflict","x":"conflict"})
    assert resolve([S],["AAA"])[1]["a"] == "occupied"


def test_t05():
    b = new_book(1000000)
    b["settled"] -= 300000
    b["pending"]["later"] = 300000
    b["orders"]["other"] = {"hold":400000}
    assert proposed_size(b,S)[1] == 9
