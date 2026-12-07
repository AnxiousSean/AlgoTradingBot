"""Harness self-tests. Run: .venv/bin/python -m pytest -q tests/test_fx_harness.py"""
import datetime as dt
import os
import sys
import zoneinfo

import backtrader as bt
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import bt_harness as H  # noqa: E402
from fx import config as C  # noqa: E402
from fx import costs as K  # noqa: E402
from fx import timeutil as T  # noqa: E402
from fx.base import BaseFXStrategy  # noqa: E402

NY = zoneinfo.ZoneInfo("America/New_York")
HAVE = os.path.exists(os.path.join(C.BARS, "EURUSD_H1.parquet")) and os.path.exists(os.path.join(C.BARS, "USDJPY_H1.parquet"))


# ---------------------------------------------------------------- time helpers (no zoneinfo in bot)
def test_ny_offset_matches_zoneinfo_2016_2027():
    t = dt.datetime(2016, 1, 1)
    while t < dt.datetime(2028, 1, 1):
        ref = t.replace(tzinfo=dt.timezone.utc).astimezone(NY).utcoffset().total_seconds() / 3600
        assert T.ny_offset_hours(t) == ref, t
        t += dt.timedelta(minutes=30)


def test_last_reset_and_gft_day():
    t = dt.datetime(2016, 1, 1, 0, 7)
    while t < dt.datetime(2027, 1, 1):
        r = T.last_reset_utc(t)
        rny = r.replace(tzinfo=dt.timezone.utc).astimezone(NY)
        assert (rny.hour, rny.minute) == (17, 0), (t, rny)
        assert r <= t < r + dt.timedelta(hours=25), (t, r)
        assert T.gft_day(t) == (rny + dt.timedelta(days=1)).date()
        t += dt.timedelta(hours=7, minutes=13)


# ---------------------------------------------------------------- P&L arithmetic vs Studio's own numbers
class _Const:
    def __init__(self, v):
        self.v = v

    def at(self, when):
        return self.v


def _ci(pair, f):
    return H.FXCommInfo(pair=pair, costs=K.ZERO, conv=_Const(f), clock=lambda: dt.datetime(2024, 1, 1))


def test_pnl_matches_studio_eurusd():
    # Studio: 0.01 lot EURUSD 1.09754 -> 1.09621 : pnl = -1.33
    assert _ci("EURUSD", 1.0).profitandloss(0.01, 1.09754, 1.09621) == pytest.approx(-1.33, abs=1e-6)


def test_pnl_matches_studio_usdjpy():
    # Studio: 0.01 lot USDJPY 145.249 -> 145.133 : pnl = -0.7992 (converted at the exit rate)
    assert _ci("USDJPY", 1 / 145.133).profitandloss(0.01, 145.249, 145.133) == pytest.approx(-0.7992, abs=1e-4)


def test_margin_1_to_50():
    # Studio: 0.01 lot EURUSD at 1.09754 -> margin 21.95
    assert 0.01 * _ci("EURUSD", 1.0).get_margin(1.09754) == pytest.approx(21.95, abs=0.01)


def test_commission_and_slippage_per_side():
    ci = H.FXCommInfo(pair="EURUSD", costs=K.CostConfig(commission=5.0, slippage_pips=0.3, spread_scale=0),
                      conv=_Const(1.0), clock=lambda: dt.datetime(2024, 1, 1))
    assert ci.getcommission(1.0, 1.1) == pytest.approx(5.0 + 3.0)    # $5 + 0.3 pip x $10


def test_spread_schedule():
    assert K.spread_pips("EURUSD", dt.datetime(2024, 1, 3, 12)) == pytest.approx(0.4)
    assert K.spread_pips("EURUSD", dt.datetime(2024, 1, 3, 21)) == pytest.approx(0.4 * K.ROLLOVER_MULT)
    assert K.spread_pips("EURUSD", dt.datetime(2024, 1, 3, 2)) == pytest.approx(0.4 * K.ASIA_MULT)


# ---------------------------------------------------------------- fills on real data
class OneTrade(BaseFXStrategy):
    """Enter at the bar whose START is `at`, exit `hold` bars later with close()."""
    params = (("at", None), ("side", 1), ("hold", 4), ("lots", 1.0))

    def __init__(self):
        super().__init__()
        self.rec = {}
        self.k = None

    def next(self):
        if self.bar_start() == self.p.at:
            self.rec["signal_close"] = self.data.close[0]
            self.rec["next_open"] = None
            (self.buy if self.p.side > 0 else self.sell)(size=self.p.lots)
            self.k = len(self)
        elif self.k is not None and len(self) == self.k + 1:
            self.rec["next_open"] = self.data.open[0]
            self.rec["entry_bar"] = self.bar_start()
        if self.k is not None and len(self) == self.k + self.p.hold:
            self.close()

    def notify_order(self, o):
        if o.status == o.Completed:
            self.rec.setdefault("fills", []).append((o.isbuy(), o.executed.price, self.bar_start()))


AT = dt.datetime(2024, 1, 10, 12)      # Wednesday 12:00 UTC, liquid


@pytest.mark.skipif(not HAVE, reason="data not built")
@pytest.mark.parametrize("side", [1, -1])
def test_market_fills_next_open_no_lookahead_zero_cost(side):
    r = H.run(OneTrade, "EURUSD", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT, side=side), costs=K.ZERO)
    rec = r["strategy"].rec
    fills = rec["fills"]
    assert fills[0][1] == pytest.approx(rec["next_open"])          # filled at NEXT bar open, not signal close
    assert fills[0][2] == AT + dt.timedelta(hours=1)
    t = r["trades"].iloc[0]
    exp = side * (fills[1][1] - fills[0][1]) * C.LOT_SIZE
    assert t.pnl_net == pytest.approx(exp, abs=1e-6)


@pytest.mark.skipif(not HAVE, reason="data not built")
@pytest.mark.parametrize("side", [1, -1])
def test_spread_charged_once_per_round_trip(side):
    z = H.run(OneTrade, "EURUSD", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT, side=side), costs=K.ZERO)["trades"].iloc[0]
    s = H.run(OneTrade, "EURUSD", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT, side=side), costs=K.CostConfig(commission=0, slippage_pips=0, swap=False))["trades"].iloc[0]
    # one spread (0.4 pip = $4 per lot) in liquid hours, paid on the buy leg
    assert z.pnl_net - s.pnl_net == pytest.approx(4.0, abs=1e-6)


@pytest.mark.skipif(not HAVE, reason="data not built")
def test_swap_triple_on_wednesday():
    costs = K.CostConfig(spread_scale=0, commission=0, slippage_pips=0, swap=True)
    # enter Wed 10 Jan 2024 12:00 UTC, hold 24 bars -> crosses Wed 17:00 NY rollover once (x3)
    r = H.run(OneTrade, "EURUSD", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT, hold=12), costs=costs)
    assert r["swap"] == pytest.approx(3 * K.SWAP_USD_PER_LOT_NIGHT["EURUSD"])
    r = H.run(OneTrade, "EURUSD", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT + dt.timedelta(days=1), hold=12), costs=costs)
    assert r["swap"] == pytest.approx(K.SWAP_USD_PER_LOT_NIGHT["EURUSD"])


@pytest.mark.skipif(not HAVE, reason="data not built")
def test_usdjpy_pnl_in_usd():
    r = H.run(OneTrade, "USDJPY", "H1", dt.datetime(2024, 1, 8), dt.datetime(2024, 1, 20),
              params=dict(at=AT), costs=K.ZERO)
    f = r["strategy"].rec["fills"]
    t = r["trades"].iloc[0]
    approx = (f[1][1] - f[0][1]) * C.LOT_SIZE / f[1][1]
    assert t.pnl_net == pytest.approx(approx, rel=0.01)
