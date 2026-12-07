"""Phase 2 strategy candidates. All share GuardedStrategy (PropGuard + the common rules):
  * stop loss on every trade (bracket stop leg submitted with the entry)
  * one position per symbol, never an opposite one (asserted)
  * signals on CLOSED bars only (next() runs after the bar closed; market orders fill at the next open)
  * no new entries Friday from 17:00 UTC, flat by Friday 20:00 UTC
  * at most 4 tunable parameters per candidate (listed in TUNABLE)
Only backtrader / math / datetime are used, so the code can be ported to a Studio bot.
"""
import datetime as dt
import math

import backtrader as bt

from fx import config as C
from fx import timeutil as T
from fx.base import BaseFXStrategy
from fx.propguard import PropGuard


class GuardedStrategy(BaseFXStrategy):
    params = (("guard_cfg", None), ("weekend_flat", True))

    def __init__(self):
        super().__init__()
        cfg = dict(self.p.guard_cfg or {})
        cfg.setdefault("ACCOUNT_START", self.p.account_start)
        cfg.setdefault("RISK_PCT", self.p.risk_pct)
        self.guard = PropGuard(cfg, log=self._glog, gft_day=T.gft_day)
        self.legs = []            # alive orders that belong to the current position / pending entry
        self.skips = {}           # reason -> count
        self.entry_len = None     # len(self) when the position was opened
        self.entries_by_day = {}
        self.pos_meta = {}

    # ---------------------------------------------------------------- plumbing
    def _glog(self, tag, msg):
        self.log("GUARD %s %s" % (tag, msg))

    def skip(self, reason):
        self.skips[reason] = self.skips.get(reason, 0) + 1

    def ci(self):
        return self.broker.getcommissioninfo(self.data)

    def unrealized(self):
        pos = self.position
        if not pos.size:
            return 0.0
        return self.ci().profitandloss(pos.size, pos.price, self.data.close[0])

    def alive_legs(self):
        self.legs = [o for o in self.legs if o.alive()]
        return self.legs

    def flatten(self, why):
        for o in self.alive_legs():
            self.cancel(o)
        if self.position.size:
            self.close()
        self.log("FLATTEN %s" % why)
        self.skip("flatten:" + why)

    # ---------------------------------------------------------------- main loop
    def next(self):
        E = self.bar_end()
        if self.in_bad_data():
            if self.position.size or self.alive_legs():
                self.flatten("bad-data window")
            return
        unreal = self.unrealized()
        act = self.guard.on_bar(E, self.broker.getvalue(), unreal)
        if act == "flatten":
            if self.position.size or self.alive_legs():
                self.flatten("guard")
            return
        if self.p.weekend_flat and self.guard.weekend_flat_due(E, self.p.tfmin):
            if self.position.size or self.alive_legs():
                self.flatten("weekend")
            return
        if self.position.size:
            if self.entry_len is None:
                self.entry_len = len(self)
            self.manage()
            return
        self.entry_len = None
        if self.alive_legs():
            # flat but orders alive: either a pending entry (managed by the strategy) or an orphan exit
            if not self.manage_pending():
                for o in self.legs:
                    self.cancel(o)
            return
        if not self.trading_allowed():
            return
        self.signal()

    # ---------------------------------------------------------------- hooks
    def signal(self):
        pass

    def manage(self):
        pass

    def manage_pending(self):
        """Return True if alive orders while flat are intentional (pending entries)."""
        return False

    # ---------------------------------------------------------------- entries
    def size_trade(self, ref_price, stop_price):
        balance = self.broker.getvalue() - self.unrealized()
        risk = self.guard.risk_usd(balance)
        lots = self.lots_for_risk(abs(ref_price - stop_price), risk)
        return lots

    def check_entry(self, lots, ref_price):
        if lots < C.LOT_STEP:
            self.skip("min lot exceeds risk")
            return False
        equity = self.broker.getvalue()
        used = abs(self.position.size) * self.ci().get_margin(ref_price)
        new = lots * self.ci().get_margin(ref_price)
        ok, why = self.guard.can_enter(self.bar_end(), equity, self.unrealized(), used, new,
                                       self.position.size != 0 or bool(self.alive_legs()))
        if not ok:
            self.skip(why)
            return False
        assert self.position.size == 0, "PropGuard: entry while a position exists"
        return True

    def market_entry(self, side, stop_price, legs, meta):
        """legs: list of (lots, tp_price or None). One bracket per leg, all market, same stop."""
        stop_price = self.round_tick(stop_price)
        orders = []
        for lots, tp in legs:
            kw = dict(size=lots, exectype=bt.Order.Market, stopprice=stop_price)
            if tp is None:
                kw["limitexec"] = None
            else:
                kw["limitprice"] = self.round_tick(tp)
            os_ = self.buy_bracket(**kw) if side > 0 else self.sell_bracket(**kw)
            orders.append([o for o in os_ if o is not None])
        for grp in orders:
            self.legs.extend(grp)
        total = sum(l for l, _ in legs)
        meta = dict(meta, dir=side, lots=total, stop=stop_price)
        self.pos_meta = meta
        self.stage_trade(None, meta)
        self.guard.on_entry(self.bar_end())
        d = self.bar_start().date()
        self.entries_by_day[d] = self.entries_by_day.get(d, 0) + 1
        self.log("ENTRY %s lots=%.2f stop=%.5f %s" % ("LONG" if side > 0 else "SHORT", total, stop_price, meta))
        return orders

    def round_tick(self, p):
        tick = C.PIP[self.p.pair] / 10.0
        return round(round(p / tick) * tick, 6)

    def notify_trade(self, trade):
        if trade.justopened and self._pending is not None:
            _, meta = self._pending
            per_unit = self.usd_per_price_unit_per_lot()
            self.trade_risk[trade.ref] = meta["lots"] * abs(trade.price - meta["stop"]) * per_unit
            self.trade_meta[trade.ref] = meta
            self._pending = None

    def replace_stop(self, old, new_price, size):
        """Cancel `old` stop (if alive) and submit a stand-alone stop at `new_price` for `size`."""
        new_price = self.round_tick(new_price)
        if old is not None and old.alive():
            self.cancel(old)
        side = self.position.size
        o = self.sell(size=size, exectype=bt.Order.Stop, price=new_price) if side > 0 else \
            self.buy(size=size, exectype=bt.Order.Stop, price=new_price)
        self.legs.append(o)
        return o

    def bars_in_trade(self):
        return 0 if self.entry_len is None else len(self) - self.entry_len


# ==================================================================== A) trend pullback, H1
class TrendPullback(GuardedStrategy):
    """EMA50 > EMA200, EMA200 rising (vs 10 bars ago), ADX(14) > adx_min. Setup: in the last 3 closed
    bars a low came within pb_atr x ATR(14) of EMA20 (mirror for shorts). Trigger: the bar closes
    beyond the prior bar's high (low). Entries 07:00-16:00 UTC, max 2 per pair per day.
    Stop: 1.5 x ATR beyond the pullback swing (lowest low / highest high of the last 5 bars).
    Exit: half at 1.5R; the other half trails a chand_atr x ATR chandelier; time stop after time_bars."""
    TUNABLE = ("adx_min", "pb_atr", "chand_atr", "time_bars")
    params = (("adx_min", 20.0), ("pb_atr", 0.5), ("chand_atr", 2.5), ("time_bars", 48),
              ("stop_atr", 1.5), ("tp_r", 1.5), ("swing_n", 5), ("max_per_day", 2),
              ("start_h", 7), ("end_h", 16))

    def __init__(self):
        super().__init__()
        d = self.data
        self.e20 = bt.ind.EMA(d.close, period=20)
        self.e50 = bt.ind.EMA(d.close, period=50)
        self.e200 = bt.ind.EMA(d.close, period=200)
        self.atr = bt.ind.ATR(d, period=14)
        self.adx = bt.ind.ADX(d, period=14)
        self.runner_stop = None
        self.runner_lots = 0.0
        self.extreme = None

    def signal(self):
        h = self.bar_start().hour
        if not (self.p.start_h <= h < self.p.end_h):
            return
        if self.entries_by_day.get(self.bar_start().date(), 0) >= self.p.max_per_day:
            return
        if self.adx[0] <= self.p.adx_min:
            return
        d, atr = self.data, self.atr[0]
        up = self.e50[0] > self.e200[0] and self.e200[0] > self.e200[-10]
        dn = self.e50[0] < self.e200[0] and self.e200[0] < self.e200[-10]
        side = 0
        if up and d.close[0] > d.high[-1] and any(d.low[-i] <= self.e20[-i] + self.p.pb_atr * self.atr[-i] for i in (1, 2, 3)):
            side = 1
        elif dn and d.close[0] < d.low[-1] and any(d.high[-i] >= self.e20[-i] - self.p.pb_atr * self.atr[-i] for i in (1, 2, 3)):
            side = -1
        if not side:
            return
        n = self.p.swing_n
        if side > 0:
            swing = min(d.low[-i] for i in range(0, n))
            stop = swing - self.p.stop_atr * atr
        else:
            swing = max(d.high[-i] for i in range(0, n))
            stop = swing + self.p.stop_atr * atr
        px = d.close[0]
        lots = self.size_trade(px, stop)
        if not self.check_entry(lots, px):
            return
        r = abs(px - stop)
        tp = px + side * self.p.tp_r * r
        first = math.floor(lots / 2 / C.LOT_STEP + 1e-9) * C.LOT_STEP
        first = round(first, 2)
        runner = round(lots - first, 2)
        legs = [(first, tp), (runner, None)] if first >= C.LOT_STEP else [(lots, None)]
        orders = self.market_entry(side, stop, legs, {"adx": round(self.adx[0], 1)})
        self.runner_stop = orders[-1][1] if len(orders[-1]) > 1 else None
        self.runner_lots = legs[-1][0]
        self.extreme = None

    def manage(self):
        if self.bars_in_trade() >= self.p.time_bars:
            self.flatten("time stop")
            return
        d = self.data
        side = 1 if self.position.size > 0 else -1
        x = d.high[0] if side > 0 else d.low[0]
        if self.extreme is None:
            self.extreme = x
        self.extreme = max(self.extreme, x) if side > 0 else min(self.extreme, x)
        ch = self.extreme - side * self.p.chand_atr * self.atr[0]
        cur = self.runner_stop.created.price if self.runner_stop is not None else None
        if self.runner_stop is not None and self.runner_stop.alive() and cur is not None:
            better = ch > cur if side > 0 else ch < cur
            beyond = ch < d.close[0] if side > 0 else ch > d.close[0]
            if better and beyond:
                self.runner_stop = self.replace_stop(self.runner_stop, ch, self.runner_lots)


# ==================================================================== B) Donchian breakout, H4
class Donchian(GuardedStrategy):
    """Close beyond the prior entry_n-bar high (low) -> enter. Initial stop stop_atr x ATR(14).
    Exit: stop trails at the prior exit_n-bar opposite channel (only tightens)."""
    TUNABLE = ("entry_n", "exit_n", "stop_atr")
    params = (("entry_n", 55), ("exit_n", 20), ("stop_atr", 2.0))

    def __init__(self):
        super().__init__()
        d = self.data
        self.hi = bt.ind.Highest(d.high, period=self.p.entry_n)
        self.lo = bt.ind.Lowest(d.low, period=self.p.entry_n)
        self.xhi = bt.ind.Highest(d.high, period=self.p.exit_n)
        self.xlo = bt.ind.Lowest(d.low, period=self.p.exit_n)
        self.atr = bt.ind.ATR(d, period=14)
        self.stop_o = None
        self.lots = 0.0

    def signal(self):
        d = self.data
        side = 1 if d.close[0] > self.hi[-1] else (-1 if d.close[0] < self.lo[-1] else 0)
        if not side:
            return
        px = d.close[0]
        stop = px - side * self.p.stop_atr * self.atr[0]
        lots = self.size_trade(px, stop)
        if not self.check_entry(lots, px):
            return
        orders = self.market_entry(side, stop, [(lots, None)], {})
        self.stop_o = orders[0][1] if len(orders[0]) > 1 else None
        self.lots = lots

    def manage(self):
        if self.stop_o is None:
            return
        side = 1 if self.position.size > 0 else -1
        ch = self.xlo[0] if side > 0 else self.xhi[0]
        cur = self.stop_o.created.price
        better = ch > cur if side > 0 else ch < cur
        beyond = ch < self.data.close[0] if side > 0 else ch > self.data.close[0]
        if self.stop_o.alive() and better and beyond:
            self.stop_o = self.replace_stop(self.stop_o, ch, self.lots)


# ==================================================================== C) quiet-session mean reversion, M15
class QuietMR(GuardedStrategy):
    """Crosses only. Entries 23:00-06:00 UTC when ADX(14) < adx_max: a close outside
    Bollinger(20, bb_dev) is faded. Stop stop_atr x ATR(14) beyond the band (or beyond the close
    if that is further out).
    Target: a close back through the middle band (exit at the next open). Hard exit 06:30 UTC."""
    TUNABLE = ("bb_dev", "adx_max", "stop_atr")
    params = (("bb_dev", 2.2), ("adx_max", 20.0), ("stop_atr", 1.0))

    def __init__(self):
        super().__init__()
        d = self.data
        self.bb = bt.ind.BollingerBands(d.close, period=20, devfactor=self.p.bb_dev)
        self.atr = bt.ind.ATR(d, period=14)
        self.adx = bt.ind.ADX(d, period=14)

    @staticmethod
    def _in_window(t):
        return t.hour >= 23 or t.hour < 6

    def signal(self):
        if not self._in_window(self.bar_start()) or self.adx[0] >= self.p.adx_max:
            return
        d = self.data
        # stop beyond the band, measured from the band or the close, whichever is further out
        if d.close[0] > self.bb.top[0]:
            side, stop = -1, max(self.bb.top[0], d.close[0]) + self.p.stop_atr * self.atr[0]
        elif d.close[0] < self.bb.bot[0]:
            side, stop = 1, min(self.bb.bot[0], d.close[0]) - self.p.stop_atr * self.atr[0]
        else:
            return
        px = d.close[0]
        lots = self.size_trade(px, stop)
        if not self.check_entry(lots, px):
            return
        self.market_entry(side, stop, [(lots, None)], {})

    def manage(self):
        E = self.bar_end()
        if E.hour == 6 and E.minute >= 30 or (6 < E.hour < 23):
            self.flatten("time 06:30")
            return
        side = 1 if self.position.size > 0 else -1
        if (side > 0 and self.data.close[0] >= self.bb.mid[0]) or (side < 0 and self.data.close[0] <= self.bb.mid[0]):
            self.flatten("target mid band")


# ==================================================================== D) London breakout CONTROL, M15
class LondonBreakout(GuardedStrategy):
    """CONTROL (expected to lose). Asian range = high/low of 00:00-06:00 UTC. From 07:00 to 10:00 UTC
    a stop entry at each side of the range (one-cancels-other). Fixed stop_pips stop, tp_r x target.
    Unfilled entries cancelled at 10:00 UTC; open trades closed at 20:00 UTC."""
    TUNABLE = ("stop_pips", "tp_r")
    params = (("stop_pips", 20.0), ("tp_r", 2.0))

    def __init__(self):
        super().__init__()
        self.day = None
        self.rh = self.rl = None
        self.placed_day = None

    def _update_range(self):
        s = self.bar_start()
        if s.date() != self.day:
            self.day = s.date()
            self.rh = self.rl = None
        if s.hour < 6:
            h, l = self.data.high[0], self.data.low[0]
            self.rh = h if self.rh is None else max(self.rh, h)
            self.rl = l if self.rl is None else min(self.rl, l)

    def next(self):
        self._update_range()
        super().next()

    def signal(self):
        E = self.bar_end()
        if not (E.hour == 7 and E.minute == 0) or self.placed_day == E.date() or self.rh is None:
            return
        pip = C.PIP[self.p.pair]
        sd = self.p.stop_pips * pip
        lots = self.size_trade(0.0, sd)
        if not self.check_entry(lots, self.data.close[0]):
            return
        self.placed_day = E.date()
        hi, lo = self.round_tick(self.rh), self.round_tick(self.rl)
        b = self.buy_bracket(size=lots, exectype=bt.Order.Stop, price=hi, stopprice=self.round_tick(hi - sd),
                             limitprice=self.round_tick(hi + self.p.tp_r * sd))
        s = self.sell_bracket(size=lots, exectype=bt.Order.Stop, price=lo, stopprice=self.round_tick(lo + sd),
                              limitprice=self.round_tick(lo - self.p.tp_r * sd), oargs=dict(oco=b[0]))
        self.legs.extend([o for o in list(b) + list(s) if o is not None])
        self.oco_mains = (b[0], s[0])
        self.stage_trade(None, dict(dir=0, lots=lots, stop=None, hi=hi, lo=lo))
        self.guard.on_entry(E)

    def notify_trade(self, trade):
        if trade.justopened and self._pending is not None:
            _, meta = self._pending
            side = 1 if trade.size > 0 else -1
            stop = meta["hi"] - self.p.stop_pips * C.PIP[self.p.pair] if side > 0 else meta["lo"] + self.p.stop_pips * C.PIP[self.p.pair]
            meta = dict(meta, dir=side, stop=stop)
            self.trade_risk[trade.ref] = meta["lots"] * abs(trade.price - stop) * self.usd_per_price_unit_per_lot()
            self.trade_meta[trade.ref] = meta
            self._pending = None

    def manage_pending(self):
        E = self.bar_end()
        if E.hour >= 10:
            for o in self.alive_legs():
                self.cancel(o)
            self._pending = None
        return True

    def manage(self):
        # the other side's entry must not stay alive once one side filled (OCO handles it; double-check)
        if self.bar_end().hour >= 20:
            self.flatten("end of day")
