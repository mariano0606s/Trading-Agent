"""Secuencias sintéticas reproducibles. Solo se escribe en directorios temporales."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import json
from ledger import balances
from reconcile import reconcile
from test_reconcile import start
from test_reservations import test_t03_concurrent


def exercise(path,rng,index):
    e=start(path,timeout=index%2==0)
    cash=1000000
    count=0
    target=rng.randint(1,5)
    actions=0
    def check():
        nonlocal actions
        actions+=1
        assert reconcile(e,1002+actions)
        b=e.cap.snapshot()
        assert b["positions"].get("AAA",{}).get("qty",0)==count
        assert b["settled"]+sum(b["pending"].values())==cash==e.broker.statement()["cash"]
        assert balances(b)["free"]>=0
    while count<target:
        q=rng.randint(1,target-count)
        price=rng.randint(9900,10000)
        ref="entry-"+str(count)
        data=dict(intent="a",execution=ref,price=price,qty=q,version=1)
        e.broker.event("fill",**data)
        assert not e.broker.event("fill",**data)
        count+=q
        cash-=price*q
        check()
        if rng.random()<.5:
            e.broker.event("correct",**(data|dict(price=price-1,version=2)))
            cash+=q
            check()
        fee=rng.randint(1,20)
        e.broker.event("fee",execution=ref,cents=fee)
        cash-=fee
        check()
    if target<5:
        e.cancel("a",1002+actions)
        e.broker.event("confirm",intent="a")
        check()
    assert not e.cap.snapshot()["orders"]
    e.protect("exit","AAA",count,1002+actions)
    while count:
        qty=rng.randint(1,count)
        price=rng.randint(9700,10100)
        ref="exit-"+str(count)
        e.broker.event("fill",intent="exit",execution=ref,qty=qty,price=price,version=1)
        count-=qty
        cash+=qty*price
        check()
        e.broker.event("settle",execution=ref)
        check()
    assert balances(e.cap.snapshot())["free"]==cash
    return actions


if __name__=="__main__":
    seed=20261228
    rng=Random(seed)
    total=0
    with TemporaryDirectory() as tmp:
        for i in range(50):
            path=Path(tmp)/str(i)
            path.mkdir()
            total+=exercise(path,rng,i)
        for i in range(10):
            path=Path(tmp)/("race"+str(i))
            path.mkdir()
            test_t03_concurrent(path)
    print(json.dumps(dict(seed=seed,cash_sequences=50,checks=total,races=10),indent=2))
