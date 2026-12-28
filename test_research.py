import sqlite3
from dataclasses import replace
import pytest
from protocol import partitions
from quant import align, features
from research import simulate, research
from test_quant import P, dataset


def test_fills():
    pairs = align(dataset(),P)
    f = features(pairs)
    trade = simulate(pairs,f,(50,51),P)[0]
    assert trade["pnl"] == pytest.approx(150*.9995 - 149*1.0005 - .10)
    assert trade["signal_session"] == f[49]["session"]
    assert simulate(pairs,f,(50,51),P,delay=1)[0]["reason"] == "warmup"
    assert simulate(pairs,f,(50,51),replace(P,initial_cash=1))[0]["reason"] == "cash"
    assert simulate(pairs,f,(50,51),P,liquidity=0)[0]["reason"] == "illiquid"


def test_registry(tmp_path):
    db = tmp_path/"lab.sqlite"
    pairs = align(dataset(),P)
    manifest = {"windows":partitions(110)}
    with pytest.raises(ValueError,match="reservado"):
        research(db,manifest,pairs,features(pairs),P)
    dev = pairs[:88]
    for i in (1,2):
        assert research(db,manifest,dev,features(dev),P) == i
    with pytest.raises(KeyError):
        research(db,manifest,dev,[{"bad":1}]*88,P)
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT state FROM trials ORDER BY id").fetchall() == [
            ("FROZEN",),("FROZEN",),("FAILED",)]
