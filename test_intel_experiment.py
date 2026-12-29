from intel_demo import documents
from intel_experiment import experiment,prepare,ARMS
from market_intelligence import Intelligence
from strategy_demo import sample
from strategies import VARIANTS


def test_matched_runs():
    rows=sample()
    summary,logs,trace=experiment(rows,documents(rows),"BORROW_SIM")
    assert len(logs)==3 and set(summary)==set(VARIANTS)
    assert all(len(logs[a][v]["decisions"])==len(rows) for a in ARMS for v in VARIANTS)
    for t in trace:
        b=t["blocked"]
        assert b["calendar"]<=b["news"]<=b["model"]
    for stage in ("news","model"):
        assert any(s["increment"][stage]["count"] for s in summary.values())


def test_fail_closed():
    rows=sample()
    summary,_,trace=experiment(rows,[])
    assert all(t["calendar"]==["missing_calendar"] for t in trace)
    assert not any(s["arms"][a]["count"] for s in summary.values() for a in ARMS)


def test_prefix_and_no_override():
    rows=sample()
    rows[70]["event"]=True
    rows[75]["open_event"]=True
    docs=documents(rows)
    panels,trace=prepare(rows,Intelligence(docs))
    assert all(bars[70]["event"] and bars[75]["open_event"] for bars in panels.values())
    assert trace[:52]==prepare(rows[:52],Intelligence(docs[:3]))[1]
