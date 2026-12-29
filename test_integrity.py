from dataclasses import replace
import json
import polars as pl
import pytest
from lab import generate,run
from protocol import Protocol,partitions
from quant import align,features
from research import simulate
from test_quant import dataset,P


def test_r11(tmp_path):
    raw=tmp_path/"full.csv"
    cutoff=generate(raw)
    p=Protocol("SIM","SPY_SIM")
    report=run(raw,tmp_path,"control",cutoff,p,True)
    sessions=json.loads(report.read_bytes())["manifest"]["sessions"]
    assert len(set(sessions[160:])&set(sessions[partitions(199)["final"][0]:199]))==39
    shorter=tmp_path/"short.csv"
    df=pl.read_csv(raw)
    df.head(df.height-2).write_csv(shorter)
    with pytest.raises(ValueError,match="ya abierto"):
        run(shorter,tmp_path,"control",cutoff,replace(p,threshold=.001),True)
    assert run(raw,tmp_path,"control",cutoff,p,True)==report


def test_r12():
    pairs=align(dataset(),P)
    f=features(pairs)
    p=replace(P,commission=149.95)
    a=simulate(pairs,f,(50,51),p)[0]
    pairs[50][0]["close"]=151
    b=simulate(pairs,f,(50,51),p)[0]
    assert a["reason"]==b["reason"]=="filled"
    assert a["entry"]==b["entry"]
    assert b["pnl"]-a["pnl"]==pytest.approx(1-p.side_bps/10000)


def test_independent_pnl():
    from independent import check_ledger
    pairs=align(dataset(),P)
    ledger=simulate(pairs,features(pairs),(50,51),P)
    ledger[0]["exit"]+=1
    ledger[0]["pnl"]+=1
    ledger[0]["cash"]+=1
    with pytest.raises(ValueError,match="independiente"):
        check_ledger(pairs,ledger,(50,51),P)


def test_overlapping_writers(tmp_path):
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor
    from protocol import protect_sessions
    def claim(i):
        with sqlite3.connect(tmp_path/"lab.sqlite") as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS trials(protocol_id TEXT,manifest TEXT,state TEXT)")
            try:
                protect_sessions(db,"A",["1","2","3"][i:i+2],str(i),(0,2))
            except ValueError as exc:
                assert "ya abierto" in str(exc)
                return False
        return True
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(claim,[0,1]))==[False,True]


@pytest.mark.parametrize("change",["shift","protocol","content","benchmark","signal","cut","owner"])
def test_a05_gate(tmp_path,change,monkeypatch):
    import sqlite3
    import research
    from lab import load
    raw=tmp_path/"bars.csv"
    t=generate(raw)
    p=Protocol("SIM","SPY_SIM")
    m=json.loads(run(raw,tmp_path,"control",t,p,True).read_bytes())["manifest"]
    pairs=load(raw,tmp_path,"control",t,p)[1]
    dev=pairs[:160]
    if change=="shift":
        dev=pairs[40:]
    if change=="owner":
        # Una reserva de la misma clave tampoco da permiso para entrenar.
        from protocol import fingerprint
        with sqlite3.connect(tmp_path/"lab.sqlite") as conn:
            conn.execute("INSERT INTO holdout VALUES(?,?,?)",(p.asset,m["sessions"][0],fingerprint(m)))
    if change=="protocol":
        p=replace(p,threshold=.001)
    if change=="content":
        dev[10][0]["open"]+=1
    if change=="benchmark":
        dev[15][1]["asset_id"]="different"
    if change=="cut":
        m["windows"]["folds"][0][1]+=1
    signals=features(dev)
    if change=="signal":
        signals[-1]["rs"]=42
    db=tmp_path/"lab.sqlite"
    monkeypatch.setattr(research,"simulate",lambda *a:pytest.fail("Se abrió el ensayo"))
    with pytest.raises(ValueError):
        research.research(db,m,dev,signals,p)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT state FROM trials ORDER BY id DESC LIMIT 1").fetchone()==("REJECTED",)
