from datetime import datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo
import exchange_calendars as xc

LIMA = ZoneInfo("America/Lima")
NY = ZoneInfo("America/New_York")


def utc(value):
    ts = datetime.fromisoformat(str(value))
    if ts.tzinfo is None:
        raise ValueError("Se requiere zona horaria")
    return ts.astimezone(timezone.utc)


@lru_cache
def calendar(year):
    return xc.get_calendar("XNYS", start=f"{year-1}-01-01", end=f"{year+1}-12-31")


@lru_cache
def close(day):
    return calendar(day.year).session_close(day.isoformat()).to_pydatetime()


@lru_cache(maxsize=4096)
def window(day):
    cal = calendar(day.year)
    end = cal.sessions.get_loc(day.isoformat())
    return tuple(cal.sessions[end-20:end+1].date)
