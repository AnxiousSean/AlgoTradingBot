"""Base class for the FX research strategies: Studio-compatible time handling, risk-based lot
sizing (rounded DOWN to the lot step), and trade bookkeeping (initial risk -> R multiples).
Only uses what the Studio bot can also use (backtrader, math, datetime)."""
import datetime as dt
import math

import backtrader as bt

from fx import config as C
from fx import timeutil as T


class BaseFXStrategy(bt.Strategy):
    params = (("pair", "EURUSD"), ("tfmin", 60), ("trade_start", None), ("risk_pct", 0.5),
              ("account_start", 25_000.0), ("verbose", False))

    def __init__(self):
        self.trade_risk = {}
        self.trade_meta = {}
        self._pending = None      # (risk_usd, meta) for the next opened trade

    # --- time: Studio stamps bars at END - 1 ms (UTC) ---
    def bar_start(self, ago=0):
        return T.bar_start_from_stamp(self.data.datetime.datetime(-ago), self.p.tfmin)

    def bar_end(self, ago=0):
        return T.round_minute(self.data.datetime.datetime(-ago))

    def trading_allowed(self):
        """New entries allowed? (after the warm-up, outside damaged-data windows)"""
        t = self.bar_start()
        if self.p.trade_start is not None and t < self.p.trade_start:
            return False
        return not C.in_bad_window(t)

    def in_bad_data(self):
        """True inside a damaged-data window: strategies must be flat (research harness only)."""
        return C.in_bad_window(self.bar_start())

    # --- money ---
    def usd_per_price_unit_per_lot(self):
        ci = self.broker.getcommissioninfo(self.data)
        return ci.profitandloss(1.0, 0.0, 1.0)      # = LOT_SIZE * quote->USD factor

    def lots_for_risk(self, stop_distance, risk_usd):
        per_lot = stop_distance * self.usd_per_price_unit_per_lot()
        if per_lot <= 0:
            return 0.0
        lots = math.floor(risk_usd / per_lot / C.LOT_STEP + 1e-9) * C.LOT_STEP
        return min(round(lots, 2), C.MAX_LOTS)

    def stage_trade(self, risk_usd, meta):
        self._pending = (risk_usd, meta)

    def notify_trade(self, trade):
        if trade.justopened and self._pending is not None:
            self.trade_risk[trade.ref], self.trade_meta[trade.ref] = self._pending
            self._pending = None

    def log(self, msg):
        if self.p.verbose:
            print("%s %s" % (self.bar_start(), msg))
