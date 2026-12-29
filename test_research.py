import sqlite3
from dataclasses import replace
import pytest
from protocol import contract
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
    manifest = contract(pairs,P)
    with pytest.raises(ValueError,match="reservado"):
        research(db,manifest,pairs,features(pairs),P)
    dev = pairs[:88]
    for i in (2,3):
        assert research(db,manifest,dev,features(dev),P) == i
    with pytest.raises(ValueError,match="Indicadores"):
        research(db,manifest,dev,[{"bad":1}]*88,P)
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT state FROM trials ORDER BY id").fetchall() == [
            ("REJECTED",),("FROZEN",),("FROZEN",),("REJECTED",)]


def test_failed_run(tmp_path,monkeypatch):
    import research as module
    pairs=align(dataset(),P)
    def fail(*args):
        raise RuntimeError("fallo simulado")
    monkeypatch.setattr(module,"simulate",fail)
    db=tmp_path/"db"
    with pytest.raises(RuntimeError):
        research(db,contract(pairs,P),pairs[:88],None,P)
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT state FROM trials").fetchone()==("FAILED",)
