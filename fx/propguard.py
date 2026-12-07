"""PropGuard: the GFT risk module. Identical logic in the local harness and the Studio bot.

Plain Python + datetime only (no backtrader, numpy, zoneinfo or getattr), so it can be pasted into
a Studio bot unchanged. The strategy feeds it the numbers it needs on every closed bar:
    now_utc (bar end), equity (broker.getvalue()), unrealized P&L of this bot's position.

Rules (funded $25k account, see ACCOUNT.md):
  * risk per trade = RISK_PCT of the current balance, scaled down by drawdown from the peak balance:
      DD >= 2% -> x0.75, DD >= 4% -> x0.5, DD >= DD_HALT_PCT (6%) -> no new trades (halt + alert)
  * daily guard vs the day's base (max(balance, equity) at the 17:00 New York reset):
      day P&L <= -DAILY_STOP_NEW_PCT (1.5%) -> no new trades today
      day P&L <= -DAILY_FLATTEN_PCT (2.5%)  -> close everything, no trades until the next reset
  * account floor: equity <= ACCOUNT_START * (1 - FLOOR_PCT) -> close all and halt for good
  * target lock (evaluation only): balance >= ACCOUNT_START * (1 + TARGET_PCT) -> close all, stop
  * Goat Guard backstop: this bot's floating loss >= FLOAT_CAP_PCT of ACCOUNT_START -> close
  * margin: new trade only if total margin after it stays < MARGIN_MAX_PCT of equity
  * news: no entries within NEWS_WINDOW_MIN of any time in NEWS_UTC
  * weekend: no entries from Friday ENTRY_CUTOFF_FRI_UTC, flat by FLAT_BY_FRI_UTC
"""
import datetime as _dt

DEFAULTS = dict(
    ACCOUNT_START=25000.0,
    RISK_PCT=0.5,
    DD_STEPS=((2.0, 0.75), (4.0, 0.5)),
    DD_HALT_PCT=6.0,
    DAILY_STOP_NEW_PCT=1.5,
    DAILY_FLATTEN_PCT=2.5,
    FLOOR_PCT=7.0,
    TARGET_PCT=0.0,            # 0 = funded, no target lock
    FLOAT_CAP_PCT=1.0,         # per-bot floating-loss backstop (Goat Guard is 2% combined)
    MARGIN_MAX_PCT=50.0,
    NEWS_UTC=(),               # tuple of naive UTC datetimes
    NEWS_WINDOW_MIN=15,
    ENTRY_CUTOFF_FRI_UTC=17,   # hour
    FLAT_BY_FRI_UTC=20,        # hour
    INACTIVITY_ALERT_DAYS=21,
)


class PropGuard(object):
    def __init__(self, cfg=None, log=None, gft_day=None):
        c = dict(DEFAULTS)
        if cfg:
            c.update(cfg)
        self.c = c
        self.log = log or (lambda tag, msg: None)
        self.gft_day = gft_day            # function utc -> trading day (17:00 NY reset)
        self.peak_balance = c["ACCOUNT_START"]
        self.day = None
        self.day_base = None
        self.day_blocked = False          # -1.5%: no new trades today
        self.day_flat = False             # -2.5%: flat until next reset
        self.halted = None                # reason string once permanently halted
        self.last_trade_utc = None
        self.events = []                  # (utc, tag, detail) for reports
        self.alerted_inactive = False

    # ------------------------------------------------------------------ helpers
    def _ev(self, now, tag, msg):
        self.events.append((now, tag, msg))
        self.log(tag, msg)

    def dd_mult(self, balance):
        dd = 100.0 * (self.peak_balance - balance) / self.peak_balance
        m = 1.0
        for lvl, mult in self.c["DD_STEPS"]:
            if dd >= lvl:
                m = mult
        return m, dd

    def risk_usd(self, balance):
        m, _ = self.dd_mult(balance)
        return balance * self.c["RISK_PCT"] / 100.0 * m

    # ------------------------------------------------------------------ every closed bar
    def on_bar(self, now, equity, unrealized):
        """Update state. Returns 'flatten' if all positions must be closed now, else None."""
        c = self.c
        balance = equity - unrealized
        if balance > self.peak_balance:
            self.peak_balance = balance
        day = self.gft_day(now)
        if day != self.day:
            self.day = day
            self.day_base = max(balance, equity)
            if self.day_blocked or self.day_flat:
                self._ev(now, "DAY_RESET", "new trading day %s, daily guard cleared" % day)
            self.day_blocked = False
            self.day_flat = False
        act = None
        if self.halted is None:
            if equity <= c["ACCOUNT_START"] * (1 - c["FLOOR_PCT"] / 100.0):
                self.halted = "floor"
                self._ev(now, "HALT_FLOOR", "equity %.2f <= floor, closing all, bot halted" % equity)
                act = "flatten"
            elif c["TARGET_PCT"] > 0 and balance >= c["ACCOUNT_START"] * (1 + c["TARGET_PCT"] / 100.0):
                self.halted = "target"
                self._ev(now, "TARGET_LOCK", "balance %.2f reached target, closing all" % balance)
                act = "flatten"
            else:
                m, dd = self.dd_mult(balance)
                if dd >= c["DD_HALT_PCT"]:
                    self.halted = "drawdown"
                    self._ev(now, "HALT_DD", "drawdown %.2f%% from peak %.2f: no new trades, ALERT" % (dd, self.peak_balance))
        day_pnl_pct = 100.0 * (equity - self.day_base) / c["ACCOUNT_START"]
        if not self.day_flat and day_pnl_pct <= -c["DAILY_FLATTEN_PCT"]:
            self.day_flat = True
            self.day_blocked = True
            self._ev(now, "DAILY_FLATTEN", "day P&L %.2f%%: closing all until next reset" % day_pnl_pct)
            act = "flatten"
        elif not self.day_blocked and day_pnl_pct <= -c["DAILY_STOP_NEW_PCT"]:
            self.day_blocked = True
            self._ev(now, "DAILY_STOP_NEW", "day P&L %.2f%%: no new trades today" % day_pnl_pct)
        if unrealized <= -c["FLOAT_CAP_PCT"] / 100.0 * c["ACCOUNT_START"]:
            self._ev(now, "FLOAT_CAP", "floating loss %.2f: closing this bot's position" % unrealized)
            act = "flatten"
        if self.last_trade_utc is not None and not self.alerted_inactive:
            if (now - self.last_trade_utc).days >= c["INACTIVITY_ALERT_DAYS"]:
                self.alerted_inactive = True
                self._ev(now, "INACTIVITY", "no trade for %d days (GFT breach at 30)" % c["INACTIVITY_ALERT_DAYS"])
        return act

    # ------------------------------------------------------------------ before an entry
    def weekend_flat_due(self, bar_end, tf_minutes):
        """True if a position must be closed now to be flat by Friday FLAT_BY_FRI_UTC."""
        if bar_end.weekday() != 4:
            return bar_end.weekday() == 5
        cutoff = bar_end.replace(hour=self.c["FLAT_BY_FRI_UTC"], minute=0, second=0, microsecond=0)
        return bar_end >= cutoff - _dt.timedelta(minutes=tf_minutes)

    def can_enter(self, now, equity, unrealized, margin_used, margin_new, has_position):
        """(ok, reason). `now` = bar end (decision time, UTC)."""
        c = self.c
        if has_position:
            return False, "already in a position (one per symbol, never opposite)"
        if self.halted:
            return False, "halted: " + self.halted
        if self.day_flat or self.day_blocked:
            return False, "daily guard"
        if now.weekday() == 4 and now.hour >= c["ENTRY_CUTOFF_FRI_UTC"]:
            return False, "friday cutoff"
        if now.weekday() >= 5:
            return False, "weekend"
        w = _dt.timedelta(minutes=c["NEWS_WINDOW_MIN"])
        for t in c["NEWS_UTC"]:
            if t - w <= now <= t + w:
                return False, "news blackout %s" % t
        if equity <= 0 or 100.0 * (margin_used + margin_new) / equity >= c["MARGIN_MAX_PCT"]:
            return False, "margin"
        return True, "ok"

    def on_entry(self, now):
        self.last_trade_utc = now
        self.alerted_inactive = False
