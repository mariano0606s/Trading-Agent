from market_intelligence import Intelligence,Classifier
from test_intel_feed import DOC,T,LATER,END
from test_intel_facts import NEWS
from intel_facts import extract,source_ref


def test_classifier():
    c=Classifier()
    assert c.predict("Investigación por fraude y crisis de liquidez")=="risk"
    assert c.predict("Regular conference presentation scheduled")=="routine"
    assert c.predict("texto sin evidencia")=="unknown"


def test_latency_cache_and_expiration():
    d=DOC|dict(text="factory shutdown supply disruption")
    a=Intelligence([d])
    assert not a.context("SIM",T)["documents"]
    assert a.context("SIM",LATER)["model"][0][1]=="unavailable"
    assert a.context("SIM","2024-03-11T15:15:01Z")["model"][0][1]=="risk"
    assert len(a.cache)==1
    assert not a.context("SIM",END)["documents"]


def test_external_replay():
    key=source_ref(NEWS)["digest"]
    at="2024-03-11T15:16Z"
    payload=extract(NEWS)|dict(generated=LATER,model="recorded",inference="routine")
    record=dict(received=at,payload=payload)
    a=Intelligence([NEWS],{key:record})
    assert a.context("SIM",LATER)["model"][0][1]=="unavailable"
    assert not a.context("SIM",at)["model"]
    for bad in ({},{key:record|dict(payload=payload|dict(order="SELL"))}):
        c=Intelligence([NEWS],bad).context("SIM",at)
        assert c["model"][0][1]=="unavailable" and "order" not in c["documents"][0]


def test_facts_and_model_do_not_override_calendar():
    a=Intelligence([NEWS|dict(text="Revenue: 99 USD")])
    c=a.context("SIM",LATER)
    assert c["calendar"]==["missing_calendar"]
    assert c["news"][0][1]=="invalid_fact"
