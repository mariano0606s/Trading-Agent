from dataclasses import asdict
import pytest
from intelligence import demo,strict_json
from intel_experiment import experiment
from patterns import Rules
from readiness import evaluate,inspect_variant
from strategies import VARIANTS


def test_offline_only(tmp_path):
    report=evaluate(tmp_path)
    assert report["synthetic"] and not report["live_authorized"]
    assert not report["external_paper_authorized"]
    for profile,variants in report["profiles"].items():
        assert set(variants)==set(VARIANTS)
        for v,item in variants.items():
            if profile=="CASH" and v.endswith("-S"):
                assert item["verdict"]=="NOT_PERMITTED" and not any(item["counts"].values())
            else:
                assert item["verdict"]=="INSUFFICIENT_EVIDENCE"


def test_tampered_cost():
    data=strict_json(demo())
    rows=data["rows"]
    _,history,_=experiment(rows,data["documents"],"BORROW_SIM")
    log=history["calendar"]["P-S"]
    log["trades"][0]["borrow"]+=1
    with pytest.raises(ValueError,match="contable"):
        inspect_variant(log,rows,asdict(Rules()),"P-S","BORROW_SIM")
