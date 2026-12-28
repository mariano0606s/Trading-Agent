import pytest
from market import utc
from validator import validate

CUT = utc("2024-03-11T20:10Z")


def bar(day="2024-03-11", ts="2024-03-11T20:00Z"):
    return dict(row=1, asset_id="1", symbol="ABC", session=day, status="active",
                open=20, low=19, high=21, close=20, bid=19.99, ask=20.01,
                volume=2500000, market_cap=2e9, adjusted_close=20, split=1, dividend=0,
                event_at=ts, published_at=ts, received_at=ts, available_at=ts)


@pytest.mark.parametrize("change,reason", [
    ({"published_at":"2024-03-11T16:15-04:00"}, "future"),
    ({"available_at":"2024-03-11T20:11Z"}, "future"),
    ({"event_at":"bad"}, "invalid_time"), ({"session":"2024-03-10"}, "invalid_time"),
    ({"close":None}, "missing_number"), ({"open":22}, "ohlc"),
    ({"volume":"NaN"}, "non_finite"), ({"split":0}, "corporate_action"),
    ({"dividend":-1}, "corporate_action"), ({"bid":21}, "volume_or_quote")])
def test_t09_t24(change, reason):
    good, bad = validate([bar() | change], CUT, 60)
    assert not good and bad[0]["reason"] == reason


def test_duplicate_and_age():
    assert len(validate([bar(), bar()], CUT, 60)[1]) == 2
    assert validate([bar()], CUT, 5)[1][0]["reason"] == "stale"
    good, bad = validate([bar(), bar() | {"available_at":"2024-03-12T00:00Z"}], CUT, 60)
    assert len(good) == len(bad) == 1


@pytest.mark.parametrize("split,dividend,adjusted", [(2,0,10),(1,1,19),(2,1,9)])
def test_adjustment(split, dividend, adjusted):
    prior = bar("2024-03-08", "2024-03-08T21:00Z") | {"adjusted_close":adjusted}
    today = bar() | {"row":2,"split":split,"dividend":dividend}
    assert len(validate([today, prior], CUT, 60)[0]) == 2
    prior["adjusted_close"] = 20
    assert validate([today, prior], CUT, 60)[1][0]["reason"] == "adjustment_mismatch"
