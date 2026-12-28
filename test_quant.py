from datetime import timedelta
import pytest
from market import calendar, close
from protocol import Protocol
from quant import features, align

P = Protocol("A","SPY")


def dataset(n=110):
    data = []
    for i,d in enumerate(calendar(2024).sessions_in_range("2024-01-02","2024-12-31").date[:n]):
        for j,asset in enumerate(("A","SPY")):
            p = 100+i*(1-j)
            data.append(dict(asset_id=asset, symbol=asset, status="active", session=d,
                row=len(data)+1, open=p-1, high=p+1, low=p-1, close=p, adjusted_close=p,
                available_at=close(d), volume=10000, bid=p-.01, ask=p+.01))
    return data


def test_causality_and_values():
    pairs = align(dataset(), P)
    f = features(pairs)
    assert f[:80] == features(pairs[:80])
    assert f[48] is None and f[49]["beta"] is None and f[49]["correlation"] is None
    assert f[49]["rs"] == pytest.approx(1/148)
    assert f[49]["atr14"] == 2 and f[49]["rvol"] == 1
    assert features([(b,a) for a,b in pairs])[-1]["z20"] is None


def test_invalid_inputs():
    data = dataset()
    with pytest.raises(ValueError):
        align(data[:5]+data[6:], P)
    data[-1]["available_at"] += timedelta(minutes=11)
    with pytest.raises(ValueError, match="LOOK_AHEAD"):
        features(align(data,P))
