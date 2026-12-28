from dataclasses import replace
import pytest
from protocol import partitions, Protocol


def test_windows():
    p = partitions(103)
    assert p["final"] == (82,103)
    assert p["folds"] == ((0,61,71),(0,71,82))
    with pytest.raises(ValueError):
        partitions(99)


def test_contract():
    p = Protocol("ABC","SPY")
    for change in ({"commission":-1},{"threshold":float("nan")},{"asset":"SPY"}):
        with pytest.raises(ValueError):
            replace(p, **change)
