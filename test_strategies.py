from hashlib import sha256
import json
import sqlite3

import pytest
from strategies import compare, encode, run, VARIANTS
from strategy_demo import sample
from market import utc
from regime import permits


def test_six_paired_ledgers():
    rows = sample()
    results, summary, frames = compare(rows,account="BORROW_SIM")
    assert len(results) == len(VARIANTS) == 6
    for variant, pair in results.items():
        for label, log in pair.items():
            assert len(log["decisions"]) == len(rows)
            assert sum(log["summary"]["reasons"].values()) == len(rows)
            assert log["summary"]["count"] == len(log["trades"]) > 0
            assert log["summary"]["net"] == pytest.approx(
                sum(t["gross"] for t in log["trades"])-log["summary"]["costs"])
            last = -1
            for t in log["trades"]:
                i = t["signal_index"]
                assert i > last
                last = t["last_index"]
                assert utc(t["signal"]) < utc(t["entry_bar"]) <= utc(t["exit_bar"])
                assert utc(t["signal"]).date() == utc(t["exit_bar"]).date()
                assert frames[i] and permits(t["regime"],variant,label=="filtered")
                assert t["plan"] == log["decisions"][i]["plan"]
                assert (t["borrow"] > 0) == variant.endswith("S")
        assert summary[variant]["delta_net"] == pytest.approx(
            pair["filtered"]["summary"]["net"]-pair["base"]["summary"]["net"])


def test_cash_only():
    results,_,_ = compare(sample())
    for v in ("P-S","B-S","M-S"):
        for log in results[v].values():
            assert not log["trades"]
            assert log["summary"]["reasons"]["cash_or_no_permission"] > 0


def test_causal_decisions():
    rows = sample()
    prefix,_,_ = compare(rows[:260],account="BORROW_SIM")
    full,_,_ = compare(rows,account="BORROW_SIM")
    for v in VARIANTS:
        for label in ("base","filtered"):
            assert prefix[v][label]["decisions"] == full[v][label]["decisions"][:260]


def test_replay(tmp_path):
    raw = encode(sample())
    path = run(raw,tmp_path,"BORROW_SIM",True)
    data = path.read_bytes()
    report = json.loads(data)
    assert len(report["files"]) == 12
    for name,digest in report["files"].items():
        assert sha256((path.parent/name).read_bytes()).hexdigest() == digest
    assert run(raw,tmp_path,"BORROW_SIM",True).read_bytes() == data
    with pytest.raises(ValueError):
        run(raw,tmp_path,"LIVE",True)
    with sqlite3.connect(tmp_path/"trials.sqlite") as db:
        assert db.execute("SELECT status FROM runs ORDER BY id").fetchall() == [
            ("COMPLETE",),("COMPLETE",),("FAILED",)]


def test_audit_connection_closed(tmp_path, monkeypatch):
    opened = []
    connect = sqlite3.connect

    def track(*args, **kwargs):
        opened.append(connect(*args, **kwargs))
        return opened[-1]

    monkeypatch.setattr(sqlite3, "connect", track)
    raw = encode(sample()[:78])
    run(raw, tmp_path, "CASH", True)
    with pytest.raises(ValueError):
        run(raw, tmp_path, "LIVE", True)
    assert len(opened) == 2
    for db in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            db.execute("SELECT 1")
