# -*- coding: utf-8 -*-
"""
PDB -- Previous-Day Breakout bot for XRPUSD with PropGuard (single file, TradeLocker Studio).

Strategy (one instrument per bot, one position at a time):
  * Trading day = 17:00 -> 17:00 New York (GFT's daily reset), DST handled.
  * Trend: yesterday's close vs EMA(EMA_LEN) of daily closes -> today long-only or short-only.
  * Entry: stop order at yesterday's high (long) / low (short), live from the 2nd bar
    of the day until ENTRY_END_NY.
  * Stop loss: STOP_ATR x ATR(14, daily) from the breakout level, attached at entry.
  * Exit: at EXIT_NY (16:55 New York) on the day (entry day + HOLD_DAYS), or at the stop.
PropGuard (account protection, GFT 2-Step rules) -- see section 2 of CONFIG.

Imports: backtrader, math, datetime only.
Author: (your name) -- keep in your own git history as proof of authorship.
"""
import backtrader as bt
import math
import datetime

# =============================== CONFIG ======================================
CONFIG = dict(
    # ---- 1. instrument (VERIFY these in TradeLocker instrument info) ----------------------------------------------------
    SYMBOL="XRPUSD",
    CONTRACT_SIZE=1.0,         # units of the asset per 1.0 of order `size` (1 lot)
    LOT_STEP=0.01,             # smallest size increment the platform accepts
    MIN_LOT=0.01,
    LEVERAGE=2.0,              # GFT crypto evaluation leverage 1:2 (forex 1:100)
    # ---- 2. PropGuard -------------------------------------------------------
    ACCOUNT_START=25000.0,     # initial account size: GFT FUNDED $25,000 (max loss is static from this)
    RISK_PCT=0.3,              # % of current balance risked per trade (0.3 = all research gates pass)
    PHASE_TARGET_PCT=0.0,      # 0 = funded (no target lock); 8 / 6 only for evaluation phases
    DAILY_SOFT_PCT=1.5,        # day loss (vs reset base) -> no new entries
    DAILY_HARD_PCT=2.5,        # day loss -> close everything, wait for next reset
    FLOOR_PCT=7.0,             # equity <= start*(1-7%) -> close everything, halt for good
    DD_STEPS=((2.0, 0.75), (4.0, 0.5), (6.0, 0.25)),  # from peak balance: -2% x0.75, -4% x0.5, -6% x0.25
    DD_HALT_PCT=0.0,           # 0 = no drawdown halt (replaced by the -6% step above); FLOOR_PCT still applies
    FLOATING_LOSS_CAP_PCT=0.45,  # this bot's open loss >= 0.45% of start -> close (4 bots <= 1.8% < Goat Guard 2%)
    MAX_MARGIN_PCT=50.0,       # margin of all positions must stay below this % of equity
    NEWS_BLACKOUT_UTC=[        # paste weekly: "YYYY-MM-DD HH:MM" (UTC) red-folder releases
        # "2026-12-05 13:30",
    ],
    NEWS_WINDOW_MIN=15,
    INACTIVITY_WARN_DAYS=21,   # GFT breaches after 30 days with no trade
    # ---- 3. strategy (tuned on 2019-2023 only) --------------------------------
    EMA_LEN=20,
    ATR_LEN=14,
    STOP_ATR=1.0,
    HOLD_DAYS=1,               # 0 = exit same day, 1 = by end of next day, 2 = ...
    ENTRY_END_NY=(12, 0),      # pending entry cancelled at this New York time
    EXIT_NY=(16, 55),          # time exit (before GFT's 17:00 NY reset)
    WEEKEND_MODE="trade",      # "trade" = weekends too (confirmed for this account); "flat" = no Sat/Sun
    WARMUP_DAYS=30,            # completed days of data before the first trade
    USE_BRACKET=True,          # entry+stop as one bracket; False = stop placed after fill
    # ---- 4. platform / data ------------------------------------------------------
    DATA_UTC_OFFSET_HOURS=0.0, # data timestamps = UTC + this (see PLATFORM_NOTES.md)
    BAR_TIME_IS_OPEN=True,     # True if a bar is stamped with its OPEN time
    LIVE_ALLOWED=True,         # False blocks trading on a live feed (safety switch)
    VERBOSE=True,
)
# ============================================================================


def _ny_offset_hours(utc_dt):
    """US Eastern offset: -4 during DST (2nd Sun Mar 07:00 UTC -> 1st Sun Nov 06:00 UTC), else -5."""
    y = utc_dt.year
    mar1 = datetime.datetime(y, 3, 1)
    dst_start = mar1 + datetime.timedelta(days=(6 - mar1.weekday()) % 7 + 7, hours=7)
    nov1 = datetime.datetime(y, 11, 1)
    dst_end = nov1 + datetime.timedelta(days=(6 - nov1.weekday()) % 7, hours=6)
    return -4 if dst_start <= utc_dt < dst_end else -5


def utc_to_ny(utc_dt):
    return utc_dt + datetime.timedelta(hours=_ny_offset_hours(utc_dt))


def gft_day(ny_dt):
    """GFT trading-day label: the 17:00 NY reset starts the next day."""
    return (ny_dt + datetime.timedelta(hours=7)).date()


class PropGuard(object):
    """Account protection. Pure arithmetic: identical locally and in Studio."""

    def __init__(self, cfg, log):
        self.c = cfg
        self.log = log
        self.start = cfg["ACCOUNT_START"]
        self.peak_balance = self.start
        self.day = None
        self.day_base = self.start
        self.day_blocked = False       # soft limit hit
        self.day_halted = False        # hard limit hit (flat until reset)
        self.halted = False            # floor / dd halt / target reached: permanent
        self.halt_reason = ""
        self.target_hit = False

    # -- called on every bar ---------------------------------------------------
    def on_bar(self, day, balance, equity, equity_low):
        """returns 'close_all' if positions must be closed now, else None"""
        c = self.c
        if day != self.day:
            # GFT: day's base = higher of balance and equity at the 17:00 NY reset
            self.day = day
            self.day_base = max(balance, equity)
            if self.day_blocked or self.day_halted:
                self.log("GUARD", "daily reset: limits cleared, base=%.2f" % self.day_base)
            self.day_blocked = self.day_halted = False
        self.peak_balance = max(self.peak_balance, balance)
        action = None
        day_loss = (self.day_base - equity_low) / self.day_base * 100.0
        if not self.halted and equity_low <= self.start * (1 - c["FLOOR_PCT"] / 100.0):
            self._halt("FLOOR equity_low %.2f <= %.2f" % (equity_low, self.start * (1 - c["FLOOR_PCT"] / 100.0)))
            action = "close_all"
        dd = (self.peak_balance - balance) / self.peak_balance * 100.0
        if not self.halted and c["DD_HALT_PCT"] > 0 and dd >= c["DD_HALT_PCT"]:
            self._halt("DRAWDOWN %.2f%% from peak balance %.2f" % (dd, self.peak_balance))
            action = "close_all"
        tgt = c["PHASE_TARGET_PCT"]
        if not self.halted and tgt > 0 and balance >= self.start * (1 + tgt / 100.0):
            self.target_hit = True
            self._halt("TARGET reached: balance %.2f >= %.2f -- request next phase" % (
                balance, self.start * (1 + tgt / 100.0)))
            action = "close_all"
        open_loss = (balance - equity_low) / self.start * 100.0
        if open_loss >= c["FLOATING_LOSS_CAP_PCT"]:
            self.log("GUARD", "FLOATING LOSS %.2f%% of start >= %.2f%%: closing (Goat Guard backstop)" % (
                open_loss, c["FLOATING_LOSS_CAP_PCT"]))
            action = "close_all"
        if not self.day_halted and day_loss >= c["DAILY_HARD_PCT"]:
            self.day_halted = True
            self.log("GUARD", "DAILY HARD %.2f%% (base %.2f, equity_low %.2f): close all, wait for reset" % (
                day_loss, self.day_base, equity_low))
            action = "close_all"
        if not self.day_blocked and day_loss >= c["DAILY_SOFT_PCT"]:
            self.day_blocked = True
            self.log("GUARD", "DAILY SOFT %.2f%%: no new entries today" % day_loss)
        return action

    def _halt(self, why):
        self.halted = True
        self.halt_reason = why
        self.log("ALERT", "TRADING HALTED: " + why)

    def can_enter(self):
        if self.halted:
            return False, "halted (" + self.halt_reason + ")"
        if self.day_halted:
            return False, "daily hard limit"
        if self.day_blocked:
            return False, "daily soft limit"
        return True, ""

    def risk_scale(self, balance):
        dd = (self.peak_balance - balance) / self.peak_balance * 100.0
        s = 1.0
        for lvl, mult in self.c["DD_STEPS"]:
            if dd >= lvl:
                s = mult
        return s

    def size(self, balance, equity, entry, stop, used_margin):
        """platform size (lots) or 0 with a reason."""
        c = self.c
        dist = abs(entry - stop)
        if dist <= 0 or entry <= 0:
            return 0.0, "bad stop distance"
        risk_cash = balance * c["RISK_PCT"] / 100.0 * self.risk_scale(balance)
        units = risk_cash / dist
        lots = units / c["CONTRACT_SIZE"]
        lots = math.floor(lots / c["LOT_STEP"] + 1e-9) * c["LOT_STEP"]
        if lots < c["MIN_LOT"]:
            return 0.0, "min lot %.4f risks more than %.2f" % (c["MIN_LOT"], risk_cash)
        margin = lots * c["CONTRACT_SIZE"] * entry / c["LEVERAGE"]
        if (used_margin + margin) > equity * c["MAX_MARGIN_PCT"] / 100.0:
            return 0.0, "margin %.2f would exceed %.0f%% of equity" % (used_margin + margin, c["MAX_MARGIN_PCT"])
        return round(lots, 8), "risk %.2f (scale %.2f)" % (risk_cash, self.risk_scale(balance))


class PDBStrategy(bt.Strategy):
    params = dict(cfg=None)

    def __init__(self):
        self.c = dict(CONFIG)
        if self.p.cfg:
            self.c.update(self.p.cfg)
        self.guard = PropGuard(self.c, self.log)
        self.days = []                 # completed daily bars: dict(o,h,l,c)
        self.cur = None                # current day aggregate
        self.cur_day = None
        self.ema = None
        self.atr = None
        self.bar_len = None
        self.prev_dt = None
        self.entry_order = None
        self.stop_order = None
        self.exit_order = None
        self.pending_plan = None       # dict(side, level, stop)
        self.trade_entry_day = None
        self.trade_entry_time = None
        self.last_trade_day = None
        self.trades = []               # for parity tests
        self.open_trade = None
        self.warned_live = False

    # ------------------------------------------------------------------ utils --
    def log(self, tag, msg):
        if self.c["VERBOSE"] or tag in ("ALERT", "ERROR"):
            try:
                t = self.data.datetime.datetime(0)
            except Exception:
                t = "-"
            print("PDB|%s|%s|%s|%s" % (self.c["SYMBOL"], t, tag, msg), flush=True)

    def _times(self):
        raw = self.data.datetime.datetime(0)
        utc = raw - datetime.timedelta(hours=self.c["DATA_UTC_OFFSET_HOURS"])
        if self.prev_dt is not None:
            step = utc - self.prev_dt
            if step > datetime.timedelta(0) and (self.bar_len is None or step < self.bar_len):
                self.bar_len = step
        self.prev_dt = utc
        bl = self.bar_len or datetime.timedelta(minutes=5)
        start = utc if self.c["BAR_TIME_IS_OPEN"] else utc - bl
        return start, start + bl, bl

    def _balance_equity(self):
        equity = self.broker.getvalue()
        pos = self.position
        open_pnl = pos.size * (self.data.close[0] - pos.price) * self._mult() if pos.size else 0.0
        balance = equity - open_pnl
        if pos.size > 0:
            low = equity + pos.size * (self.data.low[0] - self.data.close[0]) * self._mult()
        elif pos.size < 0:
            low = equity + pos.size * (self.data.high[0] - self.data.close[0]) * self._mult()
        else:
            low = equity
        return balance, equity, low

    def _mult(self):
        try:
            return float(self.broker.getcommissioninfo(self.data).p.mult)
        except Exception:
            return 1.0

    def _used_margin(self):
        pos = self.position
        return abs(pos.size) * self.c["CONTRACT_SIZE"] * self.data.close[0] / self.c["LEVERAGE"]

    # ------------------------------------------------------- daily bookkeeping --
    def _roll_day(self, day, o, h, l, c):
        if self.cur_day is None:
            self.cur_day, self.cur = day, dict(o=o, h=h, l=l, c=c)
            return False
        if day == self.cur_day:
            self.cur["h"] = max(self.cur["h"], h)
            self.cur["l"] = min(self.cur["l"], l)
            self.cur["c"] = c
            return False
        done = self.cur
        prev_c = self.days[-1]["c"] if self.days else None
        tr = done["h"] - done["l"]
        if prev_c is not None:
            tr = max(tr, abs(done["h"] - prev_c), abs(done["l"] - prev_c))
        done["tr"] = tr
        self.days.append(done)
        if len(self.days) > 400:
            self.days.pop(0)
        a = 2.0 / (self.c["EMA_LEN"] + 1.0)
        self.ema = done["c"] if self.ema is None else self.ema + a * (done["c"] - self.ema)
        n = self.c["ATR_LEN"]
        if len(self.days) >= n:
            self.atr = sum(d["tr"] for d in self.days[-n:]) / n
        self.cur_day, self.cur = day, dict(o=o, h=h, l=l, c=c)
        return True

    # -------------------------------------------------------------------- next --
    def next(self):
        start, end, bl = self._times()
        ny_start, ny_end = utc_to_ny(start), utc_to_ny(end)
        day = gft_day(ny_start)
        d = self.data
        new_day = self._roll_day(day, d.open[0], d.high[0], d.low[0], d.close[0])

        if self._is_live() and not self.c["LIVE_ALLOWED"]:
            if not self.warned_live:
                self.log("ALERT", "live feed and LIVE_ALLOWED=False: not trading")
                self.warned_live = True
            return

        balance, equity, eq_low = self._balance_equity()
        act = self.guard.on_bar(day, balance, equity, eq_low)
        if act == "close_all":
            self._close_all("guard")
            return
        if self.position.size != 0 or self.entry_order is not None:
            self._check_opposite()
        if self.position.size != 0 and self.trade_entry_day is None and self.exit_order is None:
            # position exists but this bot did not open it in this run (restart / manual trade):
            # adopt it and exit at today's EXIT_NY. Do NOT add a stop (a second stop could reverse it).
            self.trade_entry_day = day - datetime.timedelta(days=self.c["HOLD_DAYS"])
            if self.c["WEEKEND_MODE"] == "flat":
                self.trade_entry_day = day
            self.log("ALERT", "found an open position (size %.6g) after a restart: will time-exit today at %02d:%02d NY. "
                     "CHECK BY HAND that its stop-loss order still exists." % (
                         self.position.size, self.c["EXIT_NY"][0], self.c["EXIT_NY"][1]))

        # time exit: the next bar would end after EXIT_NY on the exit day
        if self.position.size != 0 and self.exit_order is None and self.trade_entry_day is not None:
            ex_day = self._exit_day(self.trade_entry_day)
            ex_h, ex_m = self.c["EXIT_NY"]
            limit_t = datetime.datetime.combine(day, datetime.time(ex_h, ex_m))
            if day > ex_day or (day == ex_day and ny_end + bl > limit_t):
                self.log("EXIT", "time exit (entry day %s, hold %d)" % (self.trade_entry_day, self.c["HOLD_DAYS"]))
                self._close_position("time")

        # pending entry housekeeping
        if self.entry_order is not None:
            eh, em = self.c["ENTRY_END_NY"]
            end_t = datetime.datetime.combine(day, datetime.time(eh, em))
            if ny_start >= end_t or day != self.pending_plan["day"]:
                self.log("CANCEL", "entry window over")
                self._cancel_entry()
            elif self._in_news(start, end):
                self.log("CANCEL", "news blackout")
                self._cancel_entry()
            else:
                ok, why = self.guard.can_enter()
                if not ok:
                    self.log("CANCEL", "guard: " + why)
                    self._cancel_entry()

        if new_day:
            self._plan_day(day, start, end)
        elif (self.pending_plan is not None and self.entry_order is None and self.position.size == 0
              and self.pending_plan.get("news_cancelled") and not self._in_news(start, end)):
            self._place_entry(day, start, end, retry=True)

        if self.last_trade_day is not None:
            idle = (day - self.last_trade_day).days
            if idle >= self.c["INACTIVITY_WARN_DAYS"] and idle % 7 == 0 and new_day:
                self.log("ALERT", "no trade for %d days (GFT breaches at 30)" % idle)

    def _exit_day(self, entry_day):
        ex = entry_day + datetime.timedelta(days=self.c["HOLD_DAYS"])
        if self.c["WEEKEND_MODE"] == "flat":
            while ex > entry_day and ex.weekday() >= 5:
                ex -= datetime.timedelta(days=1)
        return ex

    def _plan_day(self, day, start, end):
        self.pending_plan = None
        if len(self.days) < max(self.c["WARMUP_DAYS"], self.c["ATR_LEN"]) or self.atr is None:
            return
        if self.position.size != 0 or self.entry_order is not None:
            self.log("SKIP", "already in a position")
            return
        if self.c["WEEKEND_MODE"] == "flat" and day.weekday() >= 5:
            return
        y = self.days[-1]
        side = 1 if y["c"] > self.ema else -1
        level = y["h"] if side > 0 else y["l"]
        stop = level - side * self.c["STOP_ATR"] * self.atr
        self.pending_plan = dict(day=day, side=side, level=level, stop=stop)
        self._place_entry(day, start, end)

    def _place_entry(self, day, start, end, retry=False):
        p = self.pending_plan
        ok, why = self.guard.can_enter()
        if not ok:
            self.log("SKIP", "guard: " + why)
            return
        if self._in_news(start, end):
            self.log("SKIP", "news blackout, will retry after")
            p["news_cancelled"] = True
            return
        price_now = self.data.close[0]
        if retry and ((p["side"] > 0 and price_now >= p["level"]) or (p["side"] < 0 and price_now <= p["level"])):
            self.log("SKIP", "level already crossed during news blackout")
            self.pending_plan = None
            return
        balance, equity, _ = self._balance_equity()
        size, why = self.guard.size(balance, equity, p["level"], p["stop"], self._used_margin())
        if size <= 0:
            self.log("SKIP", "sizing: " + why)
            self.pending_plan = None
            return
        if self.position.size * p["side"] < 0:
            self.log("ERROR", "refusing opposite position (hedge)")
            return
        if self.c["USE_BRACKET"]:
            fn = self.buy_bracket if p["side"] > 0 else self.sell_bracket
            os_ = fn(size=size, exectype=bt.Order.Stop, price=p["level"], stopprice=p["stop"], limitexec=None)
            self.entry_order, self.stop_order = os_[0], os_[1]
        else:
            fn = self.buy if p["side"] > 0 else self.sell
            self.entry_order = fn(size=size, exectype=bt.Order.Stop, price=p["level"])
        p["news_cancelled"] = False
        self.log("ORDER", "%s stop-entry %.6g size %.6g stop %.6g | %s | ema %.6g atr %.6g" % (
            "BUY" if p["side"] > 0 else "SELL", p["level"], size, p["stop"], why, self.ema, self.atr))

    # ---------------------------------------------------------------- orders --
    @staticmethod
    def _same(a, b):
        # backtrader may notify with a copy of the order: compare by reference number
        return a is not None and b is not None and a.ref == b.ref

    def notify_order(self, o):
        if o.status in (o.Submitted, o.Accepted):
            return
        if self._same(o, self.entry_order):
            if o.status == o.Completed:
                self.trade_entry_day = self.pending_plan["day"] if self.pending_plan else self.cur_day
                self.trade_entry_time = self.data.datetime.datetime(0)
                self.last_trade_day = self.trade_entry_day
                self.open_trade = dict(day=self.trade_entry_day, entry_time=self.trade_entry_time,
                                       side=1 if o.executed.size > 0 else -1,
                                       entry=o.executed.price, size=o.executed.size,
                                       stop=self.pending_plan["stop"])
                self.log("FILL", "entry %s @ %.6g size %.6g" % (
                    "LONG" if o.executed.size > 0 else "SHORT", o.executed.price, o.executed.size))
                if not self.c["USE_BRACKET"]:
                    st = self.pending_plan["stop"]
                    fn = self.sell if o.executed.size > 0 else self.buy
                    self.stop_order = fn(size=abs(o.executed.size), exectype=bt.Order.Stop, price=st)
                self.entry_order = None
                self.pending_plan = None
            elif o.status in (o.Canceled, o.Expired, o.Margin, o.Rejected):
                if o.status != o.Canceled:
                    self.log("ERROR", "entry order %s" % o.getstatusname())
                self.entry_order = None
        elif self._same(o, self.stop_order):
            if o.status == o.Completed:
                self.log("FILL", "STOP hit @ %.6g" % o.executed.price)
                self._record_exit(o.executed.price, "stop")
                self.stop_order = None
            elif o.status in (o.Canceled, o.Expired, o.Margin, o.Rejected):
                self.stop_order = None
        elif self._same(o, self.exit_order):
            if o.status == o.Completed:
                self.log("FILL", "exit @ %.6g" % o.executed.price)
                self._record_exit(o.executed.price, self.exit_reason)
                self.exit_order = None
                if self.stop_order is not None:
                    self.cancel(self.stop_order)
            elif o.status in (o.Canceled, o.Expired, o.Margin, o.Rejected):
                self.log("ERROR", "exit order %s" % o.getstatusname())
                self.exit_order = None

    def _record_exit(self, px, how):
        t = self.open_trade
        if t is None:
            return
        risk = abs(t["entry"] - t["stop"])
        t.update(exit=px, how=how, exit_time=self.data.datetime.datetime(0),
                 R=(t["side"] * (px - t["entry"]) / risk) if risk > 0 else 0.0)
        self.trades.append(t)
        self.open_trade = None
        self.trade_entry_day = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log("TRADE", "closed pnl %.2f net %.2f | value %.2f" % (trade.pnl, trade.pnlcomm, self.broker.getvalue()))

    def _cancel_entry(self):
        if self.entry_order is not None:
            self.cancel(self.entry_order)
            if self.stop_order is not None and self.c["USE_BRACKET"]:
                self.cancel(self.stop_order)
                self.stop_order = None
            self.entry_order = None

    def _close_position(self, reason):
        if self.position.size != 0 and self.exit_order is None:
            self.exit_reason = reason
            self.exit_order = self.close()

    def _close_all(self, reason):
        self._cancel_entry()
        self.pending_plan = None
        self._close_position(reason)

    def _check_opposite(self):
        if self.entry_order is not None and self.position.size != 0:
            if (self.entry_order.size > 0) != (self.position.size > 0):
                self.log("ERROR", "opposite pending entry while in a position: cancelling (no hedging)")
                self._cancel_entry()

    def _in_news(self, start, end):
        lst = self.c["NEWS_BLACKOUT_UTC"]
        if not lst:
            return False
        w = datetime.timedelta(minutes=self.c["NEWS_WINDOW_MIN"])
        for s in lst:
            try:
                t = datetime.datetime.strptime(s, "%Y-%m-%d %H:%M")
            except Exception:
                continue
            if start <= t + w and end >= t - w:
                return True
        return False

    def _is_live(self):
        try:
            return bool(self.data.islive())
        except Exception:
            return False

    def stop(self):
        b, e, _ = self._balance_equity()
        self.log("END", "balance %.2f equity %.2f trades %d halted=%s %s" % (
            b, e, len(self.trades), self.guard.halted, self.guard.halt_reason))
