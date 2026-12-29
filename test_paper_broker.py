import pytest
from paper_broker import ACCOUNT,PaperBroker

TICKET = dict(intent="a",account=ACCOUNT,qty=5,price=10000,side=1,symbol="AAA",exit=False)
FILL = dict(intent="a",execution="f1",qty=2,price=9900,version=1)


def test_t20(tmp_path):
    for options in (dict(account="REAL"),dict(mode="LIVE")):
        with pytest.raises(ValueError):
            PaperBroker(tmp_path/"broker",1000000,**options)


def test_t12(tmp_path):
    b = PaperBroker(tmp_path/"broker",1000000)
    b.submit(TICKET)
    assert b.event("fill",**FILL)
    assert not b.event("fill",**FILL)
    assert b.event("correct",**(FILL|dict(price=9800,version=2)))
    assert b.event("fee",execution="f1",cents=50)
    assert not b.event("fee",execution="f1",cents=50)
    s = PaperBroker(b.path,1000000).statement()
    assert s["cash"]==980350 and s["positions"]=={"AAA":2}
    with pytest.raises(ValueError):
        b.submit(TICKET)


def test_cancel_race(tmp_path):
    b = PaperBroker(tmp_path/"broker",1000000)
    b.submit(TICKET)
    b.event("cancel",intent="a")
    b.event("fill",**(FILL|dict(qty=5)))
    assert not b.event("confirm",intent="a")
    assert b.statement()["orders"]["a"]["state"]=="FILLED"
