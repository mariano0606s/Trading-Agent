from dataclasses import asdict, replace
import pytest
from independent import audit, verify, metrics
from quant import align, features
from research import research, simulate
from protocol import partitions
from test_quant import P, dataset


def test_deliberate_leak():
    pairs = align(dataset(),P)
    f = features(pairs)
    f[70] = f[70] | {"rs":f[71]["rs"]}
    with pytest.raises(ValueError,match="LOOK_AHEAD"):
        audit(pairs,f)
    f[70] = f[71] | {"decision":f[69]["decision"]}
    with pytest.raises(ValueError,match="disponibilidad"):
        audit(pairs,f)


def test_holdout(tmp_path):
    db = tmp_path/"db"
    pairs = align(dataset(),P)
    f = features(pairs)
    for p in (P, replace(P,threshold=.005)):
        m = dict(dataset="sample",protocol=asdict(p),windows=partitions(110),synthetic=True)
        t = research(db,m,pairs[:88],f[:88],p)
        if p == P:
            report = verify(db,t,m,pairs,f,p)
            assert report["verdict"] == "INSUFFICIENT_EVIDENCE"
            assert report["metrics"]["trades"] == 22
            assert report["stress"]["cost_2"]["net"] < report["metrics"]["net"]
            with pytest.raises(ValueError,match="modificado"):
                verify(db,t,m | {"synthetic":False},pairs,f,p)
        else:
            with pytest.raises(ValueError,match="ya abierto"):
                verify(db,t,m,pairs,f,p)


def test_zero_trades():
    pairs = align(dataset(),P)
    result = metrics(simulate(pairs,features(pairs),(88,110),P,liquidity=0),P)
    assert result["sharpe"] is result["profit_factor"] is result["expectancy"] is None
    assert result["daily_mean_ci95"] == [0,0]
