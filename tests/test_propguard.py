import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import timeutil as T  # noqa: E402
from fx.propguard import PropGuard  # noqa: E402

W = dt.datetime(2025, 1, 15, 12, 0)    # Wednesday, winter (17:00 NY = 22:00 UTC)


def g(**cfg):
    return PropGuard(cfg, gft_day=T.gft_day)


def test_risk_scales_with_drawdown():
    p = g()
    assert p.risk_usd(25000) == 125.0
    p.on_bar(W, 26000, 0)                       # new peak 26000
    assert abs(p.risk_usd(26000) - 130.0) < 1e-9
    assert abs(p.risk_usd(25480) - 25480 * 0.005 * 0.75) < 1e-9   # -2%
    assert abs(p.risk_usd(24960) - 24960 * 0.005 * 0.5) < 1e-9    # -4%


def test_drawdown_halt():
    p = g()
    p.on_bar(W, 25000, 0)
    p.on_bar(W + dt.timedelta(hours=1), 23500, 0)  # -6% from peak
    assert p.halted == "drawdown"
    ok, why = p.can_enter(W + dt.timedelta(hours=2), 23500, 0, 0, 10, False)
    assert not ok and "halted" in why


def test_daily_guard_and_reset():
    p = g(FLOAT_CAP_PCT=10.0)
    p.on_bar(W, 25000, 0)
    assert p.on_bar(W + dt.timedelta(hours=1), 24600, -400) is None      # -1.6%: stop new
    assert p.day_blocked and not p.day_flat
    assert p.can_enter(W + dt.timedelta(hours=1), 24600, -400, 0, 10, False)[0] is False
    assert p.on_bar(W + dt.timedelta(hours=2), 24350, -650) == "flatten"   # -2.6%
    assert p.day_flat
    # next 17:00 NY reset (22:00 UTC in winter) clears it
    p.on_bar(dt.datetime(2025, 1, 15, 22, 0), 24350, 0)
    assert not p.day_blocked and not p.day_flat
    assert p.can_enter(dt.datetime(2025, 1, 15, 22, 0), 24350, 0, 0, 10, False)[0]


def test_day_base_is_max_of_balance_and_equity():
    p = g()
    p.on_bar(dt.datetime(2025, 1, 15, 21, 0), 25000, 0)
    p.on_bar(dt.datetime(2025, 1, 15, 22, 0), 25500, 500)    # reset with a floating profit
    assert p.day_base == 25500


def test_floor_halts():
    p = g()
    assert p.on_bar(W, 23250, -100) == "flatten"
    assert p.halted == "floor"


def test_float_cap():
    p = g()
    assert p.on_bar(W, 24740, -260) == "flatten"     # 1% of 25k = 250


def test_entry_filters():
    p = g(NEWS_UTC=(dt.datetime(2025, 1, 15, 13, 30),))
    p.on_bar(W, 25000, 0)
    assert p.can_enter(W, 25000, 0, 0, 10, True) == (False, "already in a position (one per symbol, never opposite)")
    assert not p.can_enter(dt.datetime(2025, 1, 15, 13, 20), 25000, 0, 0, 10, False)[0]   # news
    assert p.can_enter(dt.datetime(2025, 1, 15, 13, 50), 25000, 0, 0, 10, False)[0]
    assert not p.can_enter(dt.datetime(2025, 1, 17, 17, 0), 25000, 0, 0, 10, False)[0]    # Friday 17:00
    assert p.can_enter(dt.datetime(2025, 1, 17, 16, 0), 25000, 0, 0, 10, False)[0]
    assert not p.can_enter(W, 25000, 0, 12000, 600, False)[0]                               # margin >= 50%


def test_weekend_flat():
    p = g()
    # H1: the bar ending 19:00 is the last whose close order (next open, 19:00) is before 20:00
    assert not p.weekend_flat_due(dt.datetime(2025, 1, 17, 18, 0), 60)
    assert p.weekend_flat_due(dt.datetime(2025, 1, 17, 19, 0), 60)
    assert p.weekend_flat_due(dt.datetime(2025, 1, 17, 19, 45), 15)
    assert not p.weekend_flat_due(dt.datetime(2025, 1, 16, 23, 0), 60)
