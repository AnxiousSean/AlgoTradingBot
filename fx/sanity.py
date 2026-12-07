"""Harness sanity strategies (Phase 1). A random-entry strategy has no edge: with zero costs its
average R must be ~0; with costs it must lose about the cost per trade. If not, the harness is
leaking information (look-ahead) or mis-pricing fills."""
import random

import backtrader as bt

from fx.base import BaseFXStrategy


class RandomEntry(BaseFXStrategy):
    """Every bar, with probability `p_entry`, open a random-direction trade with a bracket:
    stop = `stop_atr` x ATR(14), target = `tp_r` x stop. One position at a time. Entries
    07:00-16:00 UTC. Sized to `risk_pct` of the starting balance."""
    params = (("p_entry", 0.05), ("stop_atr", 1.5), ("tp_r", 1.5), ("seed", 1))

    def __init__(self):
        super().__init__()
        self.atr = bt.ind.ATR(self.data, period=14)
        self.rng = random.Random(self.p.seed)
        self.orders = []

    def next(self):
        if self.in_bad_data() and self.position:
            for o in self.orders:
                if o.alive():
                    self.cancel(o)
            self.close()
            return
        if not self.trading_allowed() or self.position or any(o.alive() for o in self.orders):
            return
        h = self.bar_start().hour
        if not (7 <= h < 16) or self.rng.random() > self.p.p_entry:
            return
        side = 1 if self.rng.random() < 0.5 else -1
        stop_d = self.p.stop_atr * self.atr[0]
        risk = self.p.account_start * self.p.risk_pct / 100.0
        lots = self.lots_for_risk(stop_d, risk)
        if lots <= 0:
            return
        px = self.data.close[0]
        if side > 0:
            self.orders = self.buy_bracket(size=lots, exectype=bt.Order.Market,
                                           stopprice=px - stop_d, limitprice=px + self.p.tp_r * stop_d)
        else:
            self.orders = self.sell_bracket(size=lots, exectype=bt.Order.Market,
                                            stopprice=px + stop_d, limitprice=px - self.p.tp_r * stop_d)
        self.stage_trade(lots * stop_d * self.usd_per_price_unit_per_lot(), {"dir": side})
