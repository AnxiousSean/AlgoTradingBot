"""New York time / GFT trading-day helpers WITHOUT zoneinfo (Studio's code check bans it).

This file uses only `datetime`, so the same functions can be pasted into the Studio bot.
US DST: starts 2nd Sunday of March 02:00 local (= 07:00 UTC), ends 1st Sunday of November
02:00 local (= 06:00 UTC). Valid for 2007 onwards.
"""
import datetime as _dt


def _nth_sunday(year, month, n):
    d = _dt.datetime(year, month, 1)
    first_sun = 1 + (6 - d.weekday()) % 7
    return _dt.datetime(year, month, first_sun + 7 * (n - 1))


def ny_offset_hours(utc):
    """-4 during US daylight time, -5 otherwise. `utc` is a naive UTC datetime."""
    y = utc.year
    start = _nth_sunday(y, 3, 2) + _dt.timedelta(hours=7)
    end = _nth_sunday(y, 11, 1) + _dt.timedelta(hours=6)
    return -4 if start <= utc < end else -5


def utc_to_ny(utc):
    return utc + _dt.timedelta(hours=ny_offset_hours(utc))


def gft_day(utc):
    """GFT trading day (resets 17:00 New York). Returns the date the session ENDS on,
    e.g. Monday 18:00 NY belongs to Tuesday's trading day."""
    ny = utc_to_ny(utc)
    d = ny.date()
    if ny.hour >= 17:
        d = d + _dt.timedelta(days=1)
    return d


def last_reset_utc(utc):
    """UTC time of the most recent 17:00 New York reset at or before `utc`."""
    ny = utc_to_ny(utc)
    r = ny.replace(hour=17, minute=0, second=0, microsecond=0)
    if ny < r:
        r = r - _dt.timedelta(days=1)
    # convert back: offset may differ on DST-change days, so test both
    for off in (4, 5):
        cand = r + _dt.timedelta(hours=off)
        if ny_offset_hours(cand) == -off:
            return cand
    return r + _dt.timedelta(hours=5)


def fx_week_open_utc(utc):
    """Is `utc` inside the FX week (Sun 17:00 NY -> Fri 17:00 NY)?"""
    ny = utc_to_ny(utc)
    wd, h = ny.weekday(), ny.hour
    if wd == 5:
        return False
    if wd == 4 and h >= 17:
        return False
    if wd == 6 and h < 17:
        return False
    return True


def round_minute(t):
    """Backtrader stores times as float days, so stamps drift by microseconds
    (Studio shows 22:59:59.999007 / 23:59:59.998994). Round to the nearest whole minute."""
    t = t + _dt.timedelta(seconds=30)
    return t.replace(second=0, microsecond=0)


def bar_start_from_stamp(stamp, tf_minutes):
    """Studio stamps a bar at its END minus 1 ms. Return the bar's START (UTC, whole minute)."""
    return round_minute(stamp) - _dt.timedelta(minutes=tf_minutes)
