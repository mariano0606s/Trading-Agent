from dataclasses import replace
import pytest
from paper_sample import inputs
from paper_supervisor import Supervisor,restore
from reconcile import reconcile
from test_paper_execution import desk,S,T


@pytest.mark.parametrize("payload",["early","malformed","missing","nan"])
def test_a07_failed_seal(tmp_path,payload):
    e=desk(tmp_path)
    e.prepare(S,1,T)
    backup=Supervisor(e).backup(tmp_path/"copy")
    newer=replace(S,at=T+1,intent="next")
    rows,docs=inputs([newer])
    doc=docs[0]|dict(id="fed",source="FED",kind="calendar",
                     event_at="2024-03-11T14:10Z",expires="2024-03-11T14:05Z")
    docs={"early":docs+[doc],"malformed":[{}],"missing":None,"nan":[dict(x=float("nan"))]}[payload]
    with pytest.raises(ValueError):
        e.seal_cycle([newer],rows,docs,T+1)
    assert e.snapshot()["alerts"][-1]["reason"]=="invalid_context"
    assert reconcile(e,T+2)
    with pytest.raises(ValueError):
        e.submit(S,1,T+2,T+2)
    assert not e.broker.statement()["orders"] and not e.cap.snapshot()["orders"]
    sup=restore(backup,tmp_path/"restored",e.broker,T+3)
    sup.resume(T+3,"revisión")
    assert sup.executor.prepare(S,1,T+3)["qty"]==0
    fresh=replace(newer,at=T+4)
    sup.executor.seal_cycle([fresh],*inputs([fresh]),T+4)
    assert sup.executor.prepare(fresh,1,T+4)["qty"]==1


def test_a07_unknown(tmp_path):
    e=desk(tmp_path)
    e.prepare(S,1,T)
    assert e.submit(S,1,T,T,timeout=True)=="UNKNOWN"
    assert not e.update_context(None,T+1)
    assert e.cap.snapshot()["orders"]["a"]["qty"]==1
    assert e.snapshot()["tickets"]["a"]["state"]=="UNKNOWN"
