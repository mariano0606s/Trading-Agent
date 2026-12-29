import pytest
from intel_feed import Feed,strict_json

T="2024-03-11T15:00:00Z"
LATER="2024-03-11T15:15:00Z"
END="2024-03-11T16:00:00Z"
DOC=dict(id="doc",revision=1,symbol="SIM",source="WIRE",kind="news",text="Revenue: 42 USD",
         numbers={},event_at=T,published=T,received=T,available=LATER,expires=END)
COVER=DOC|dict(id="coverage",symbol="*",source="AGENDA",kind="coverage",available=T)


def test_vintages():
    fix=DOC|dict(revision=2,available="2024-03-11T15:30Z",expires="2024-03-11T15:45Z")
    f=Feed([fix,DOC,DOC])
    assert not f.view("SIM",T) and not f.view("OTHER",LATER)
    assert f.view("SIM",LATER)==[DOC]
    assert f.view("SIM",fix["available"])==[fix]
    assert not f.view("SIM",fix["expires"])


def test_calendar():
    schedule=DOC|dict(source="FED",kind="calendar",symbol="*",event_at=END)
    with pytest.raises(ValueError,match="Ventana"):
        Feed([COVER,schedule])
    schedule["expires"]="2024-03-11T17:00Z"
    f=Feed([COVER,schedule])
    assert not f.calendar("AAA",LATER)
    assert f.calendar("AAA","2024-03-11T15:30Z")==["doc@1"]
    assert f.calendar("AAA",END)==["missing_calendar","doc@1"]


@pytest.mark.parametrize("patch",[{"source":"OTHER"},{"available":None},{"event_at":END},
                                  {"revision":True},{"received":END},{"order":"BUY"}])
def test_bad_doc(patch):
    with pytest.raises(ValueError):
        Feed([DOC|patch])


def test_strict():
    with pytest.raises(ValueError):
        strict_json('{"x":1,"x":2}')
    with pytest.raises(ValueError):
        Feed([DOC,DOC|dict(text="Otra versión")])
