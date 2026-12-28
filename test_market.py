from datetime import date
import pytest
from market import close, NY, LIMA, utc, window


def test_t27():
    with pytest.raises(ValueError):
        close(date(2024, 7, 4))
    assert close(date(2024, 11, 29)).astimezone(NY).hour == 13
    before, after = [close(date(2024, 3, i)) for i in (8, 11)]
    assert [before.hour, after.hour] == [21, 20]
    assert [t.astimezone(LIMA).hour for t in (before, after)] == [16, 15]
    assert len(window(after.date())) == 21
    with pytest.raises(ValueError):
        utc("2024-03-11T16:00")
