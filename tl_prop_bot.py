import math
import datetime as dtm

import backtrader as bt

#
# TL PROP BOT - TradeLocker Studio bot for a Goat Funded Trader account
# (set up for a FUNDED $25,000 account; see "account" settings to use it on an evaluation)
# ==============================================================================
#
# STATUS: the validated setup is STRATEGY="ORB" on NAS100 5-minute bars with the
# quiet-market filter (research/reports/orb_vol_report.md). The other strategies
# failed their tests and are kept only for research.
#
# HOW TO USE IN STUDIO
#     Copy this whole file from a plain-text editor (Notepad/TextEdit) into an
#     EMPTY Studio editor. The last line must be the "END OF FILE" comment.
#     Choose the strategy with STRATEGY below (or in Studio's parameter inputs).
#
# HOW THE FILE IS ORGANISED
#     1. SETTINGS       - the only part you normally edit
#     2. Time helpers   - converts the data's clock to New York time
#     3. PropRiskGuard  - enforces every prop-firm rule BEFORE and DURING trades
#     4. Small helpers (tick rounding, percentile, daily ATR, seeded coin)
#     5. TLPropBot      - the Backtrader strategy Studio runs
#
# Everything is plain Python plus backtrader, so you can show the source to the
# firm. It has no martingale, grid, recovery, averaging down, hedging or HFT,
# and it never raises lot size after a loss.


# =============================================================================
# 1. SETTINGS - edit these values. Percentages are written as percent (2.5 = 2.5%).
# =============================================================================
SETTINGS = dict(
    # ---- which strategy -----------------------------------------------------
    STRATEGY="ORB",                  # "RSI2" (15m/1H), "ORB" (5m), "SR" (15m/1H), "SCALP" (1m),
                                     # "NOISE" (5m or 1m) or "VWAPMR" (1m)

    # ---- account -----------------------------------------------------------
    INITIAL_BALANCE=25000.0,         # funded account size (all % limits are measured from this)
    STEP_TARGET_PCT=8.0,             # evaluations only: 8.0 for Step 1, 6.0 for Step 2
    USE_TARGET_LOCK=False,           # funded: no target, keep trading (True on an evaluation)
    TARGET_BUFFER_PCT=0.5,           # extra cushion above the target before locking

    # ---- firm limits (only used for warnings, never loosen these) ---------
    FIRM_DAILY_DD_PCT=4.0,           # firm daily drawdown (resets 5 PM New York)
    FIRM_MAX_LOSS_PCT=10.0,          # firm static max loss: equity must stay above $22,500

    # ---- the bot's own, tighter limits -------------------------------------
    INTERNAL_DAILY_STOP_PCT=2.5,     # flatten and stop for the day at -2.5% ($625)
    INTERNAL_TOTAL_STOP_PCT=7.0,     # flatten and stop for good at -7% from start ($23,250)
    RISK_PER_TRADE_PCT=0.5,          # risk per trade, % of INITIAL balance (fixed $125 on 25k);
                                     # 0.5 with the quiet-market filter: research/reports/orb_vol_report.md
    MAX_OPEN_POSITIONS=1,
    MAX_ENTRIES_PER_DAY=3,
    STOP_SLIPPAGE_BUFFER=1.5,        # assume a stop may lose 1.5x its planned amount
                                     # when checking room left before the daily/total stop
    NO_LOT_INCREASE_AFTER_LOSS=True, # after a losing trade the next lot size can't be larger
    PAUSE_AFTER_LOSSES=0,            # after this many losing trades in a row, stop opening
                                     # trades for the rest of the day (0 = off) ...
    PAUSE_DAYS=1,                    # ... and for this many more trading days

    # ---- instrument (read these from TradeLocker's instrument specs) ------
    # INSTRUMENT_PRESET="BTCUSD" replaces the instrument values below (and
    # MARKET_HOURS) with the BTCUSD ones further down; "" = use the values below.
    INSTRUMENT_PRESET="",
    # Defaults below were MEASURED in Studio on NAS100.X (probe, 2026-11-26).
    SYMBOL="NAS100.X",               # instrument name exactly as in TradeLocker
    VALUE_PER_POINT_PER_LOT=10.0,    # $ per 1.0 index point per 1 lot (0.01 lot = $0.10/pt)
    MIN_LOT=0.01,
    LOT_STEP=0.01,
    TICK_SIZE=0.01,                  # Studio rounds order prices to this
    MAX_LOT=1.50,                    # hard ceiling on any single order ($15/pt); on 25k the
                                     # 30% margin cap below binds first (about 0.5 lot)
    LEVERAGE=20.0,                   # GFT indices leverage 1:20 (Studio backtest reports 1:50).
                                     # Use the LOWER of this and your GFT account leverage.
    MARGIN_CAP_PCT=30.0,             # margin used must stay under this % of equity (firm: 80%)

    # ---- market hours --------------------------------------------------------
    # "NY_CASH": trade the US cash session below (indices).
    # "24H_UTC": crypto. The trading day runs 00:00-24:00 UTC: entries until
    # LAST_ENTRY_UTC, everything closed at DAY_FLATTEN_UTC. The weekend rules
    # further down still apply (no new trades Friday afternoon to Monday morning).
    MARKET_HOURS="NY_CASH",
    LAST_ENTRY_UTC="23:00",
    DAY_FLATTEN_UTC="23:55",

    # ---- US cash session (New York time) -----------------------------------
    SESSION_START_NY="09:30",
    SESSION_END_NY="16:00",          # open trades are closed on the last bar before this
    NO_ENTRY_FIRST_MIN=15,           # RSI2: no entries in the first 15 minutes
    LAST_ENTRY_NY="15:00",           # no new entries (or pending ORB orders) after this

    # ---- Strategy A: RSI2 trend pullback -----------------------------------
    RSI_PERIOD=2,
    RSI_LONG_ENTRY=10.0,             # buy when RSI(2) < 10 in an uptrend
    RSI_SHORT_ENTRY=90.0,            # sell when RSI(2) > 90 in a downtrend
    RSI_LONG_EXIT=70.0,              # exit a long when RSI(2) > 70
    RSI_SHORT_EXIT=30.0,             # exit a short when RSI(2) < 30
    TREND_EMA=200,                   # price above = longs only, below = shorts only
    USE_SLOW_TREND=False,            # also require price on the same side of SLOW_TREND_EMA
    SLOW_TREND_EMA=800,
    EXIT_EMA=5,                      # exit when the close crosses this EMA in our favour
    ATR_PERIOD=14,
    STOP_ATR_MULT=1.5,               # hard stop = 1.5 x ATR(14) from entry
    TIME_STOP_BARS=12,               # exit after this many bars in the trade

    # ---- Strategy B: Opening Range Breakout --------------------------------
    ORB_MINUTES=5,                   # opening range = first 5 minutes after the open
    ORB_STOP_MODE="range",           # "range" = other side of the range, "atr" = see below
    ORB_STOP_ATR_FRAC=0.10,          # with "atr": stop 0.10 x daily ATR(14) from entry
    ORB_DAILY_ATR_DAYS=14,
    ORB_TARGET_R=0.0,                # profit target in R (0 = none, exit at session end)
    ORB_DOJI_BODY_PCT=10.0,          # skip if candle body < 10% of its range
    ORB_RANGE_LOOKBACK=20,           # compare today's range with the last 20 days ...
    ORB_RANGE_MIN_PCTL=20.0,         # ... skip if below the 20th percentile
    ORB_RANGE_MAX_PCTL=90.0,         # ... or above the 90th percentile
    ORB_ENTRY_OFFSET_TICKS=1,        # entry stop order this many ticks beyond the range
    ORB_VOL_FILTER=True,             # only trade when the market is busier than usual:
                                     # daily ATR(14) as % of price >= its median of the
    ORB_VOL_LOOKBACK_DAYS=252,       # ... last 252 trading days (about one year)
    ORB_VOL_MIN_HISTORY=20,          # median of the history so far once 20 days exist (it grows
                                     # to the full 252 days); before that the fixed value below
    ORB_VOL_FALLBACK_ATR_PCT=1.8,    # fixed threshold for the first days only
    RANDOM_DIRECTION=False,          # True = random direction (same days, same brackets)
    RANDOM_SEED=42,

    # ---- Strategy C: support / resistance rejection ------------------------
    # Levels = swing highs/lows (a bar beyond SR_PIVOT_BARS bars on each side,
    # only known once those later bars exist) + the previous day's high/low.
    # Long: price comes down to a support level (touches it, or pierces it by
    # at most SR_MAX_PIERCE_ATR x ATR), then the bar closes back above it as an
    # up-bar. Short: the mirror image at resistance.
    SR_PIVOT_BARS=3,
    SR_LOOKBACK_BARS=200,            # only swing levels from the last 200 bars
    SR_USE_PREV_DAY=True,            # add previous firm day's high and low
    SR_ZONE_ATR=0.10,                # "touch" = within 0.10 x ATR of the level
    SR_MAX_PIERCE_ATR=0.50,          # deeper than this = a break, not a test
    SR_STOP_ATR=0.25,                # stop 0.25 x ATR beyond the rejection bar
    SR_MIN_RR=1.0,                   # skip unless the next level is >= 1R away
    SR_MAX_RR=3.0,                   # target = next level, capped at 3R (3R if none)
    SR_TREND_FILTER=False,           # True = longs only above TREND_EMA, shorts below

    # ---- Strategy D: SCALP - many small trend-pullback trades (1m chart) ---
    # Trend = fast EMA above slow EMA (long) or below (short). Entry when a bar
    # dips to the fast EMA and closes back on the trend side as a with-trend bar.
    # Stop just beyond that bar, small fixed-R target, short time limit.
    # Each trade is held at least MIN_HOLD_SECONDS unless the stop is hit.
    # Uses its OWN risk and entries-per-day limits (below) instead of the
    # RISK_PER_TRADE_PCT / MAX_ENTRIES_PER_DAY values above.
    SCALP_RISK_PCT=0.25,             # risk per trade, % of initial balance ($12.50 on 5k)
    SCALP_MAX_ENTRIES_PER_DAY=10,
    SCALP_FAST_EMA=9,
    SCALP_SLOW_EMA=50,
    SCALP_STOP_ATR=0.5,              # stop = bar's low/high -/+ 0.5 x ATR(14)
    SCALP_MIN_STOP_PCT=0.03,         # stop at least 0.03% of price away (~9 pts at 30,000)
    SCALP_TARGET_R=1.0,              # take profit at 1R (placed after the 2-minute hold)
    SCALP_MAX_HOLD_MIN=15,           # close after 15 minutes if neither stop nor target hit
    SCALP_COOLDOWN_MIN=5,            # wait this long after an exit before a new entry

    # ---- Strategy E: NOISE - intraday momentum out of the "noise area" -----
    # After Zarattini, Aziz & Barbon (2024), "Beat the Market: An Effective
    # Intraday Momentum Strategy". For each time of day, the noise area is the
    # average absolute move from the day's open at that time over the last
    # NOISE_LOOKBACK_DAYS days, placed around the open (widened by an overnight
    # gap). Every NOISE_CHECK_MIN minutes: go long if price closes above the
    # upper band and above VWAP, short if below the lower band and below VWAP.
    # The stop trails at max(upper band, VWAP) for longs (min(...) for shorts),
    # tightened at each check; everything is closed at the session end.
    NOISE_LOOKBACK_DAYS=14,
    NOISE_BAND_MULT=1.0,             # band width multiplier
    NOISE_CHECK_MIN=30,              # decisions only at :00 and :30 (as in the paper)
    NOISE_MIN_STOP_PCT=0.10,         # initial stop at least 0.10% of price away (~30 pts)
    NOISE_TRAIL=True,                # False = keep the first stop, exit at session end
                                     # (always False with RANDOM_DIRECTION, for a fair baseline)

    # ---- Strategy F: VWAPMR - VWAP band mean-reversion scalp (1m chart) -----
    # Price stretches beyond VWAP +- VWAPMR_BAND_SD standard deviations, then a
    # bar closes back inside the band in the reversal direction: trade back
    # toward VWAP. Stop beyond the stretch, target = VWAP (only if >= MIN_RR),
    # short time limit. VWAP here is the session's average typical price
    # (equal weight per bar), because CFD data has no real volume.
    VWAPMR_RISK_PCT=0.25,            # risk per trade, % of initial balance
    VWAPMR_MAX_ENTRIES_PER_DAY=10,
    VWAPMR_BAND_SD=2.0,
    VWAPMR_MIN_SESSION_BARS=15,      # bars since the open before bands are trusted
    VWAPMR_STOP_ATR=0.25,            # stop = stretch extreme -/+ 0.25 x ATR(14)
    VWAPMR_MIN_STOP_PCT=0.03,
    VWAPMR_MIN_RR=1.0,               # skip unless VWAP is at least 1R away
    VWAPMR_MAX_HOLD_MIN=30,
    VWAPMR_COOLDOWN_MIN=5,

    # ---- time --------------------------------------------------------------
    BAR_TIMESTAMP="close",           # Studio stamps each bar at its CLOSE (measured)
    BAR_MINUTES=0,                   # 0 = read from the data feed
    VERBOSE=True,                    # print every entry/exit/guard event
    DATA_TIMEZONE="UTC",             # clock of the bar timestamps: "UTC", "NY", or a fixed
                                     # number of hours from UTC such as 2 or 3
    MIN_HOLD_SECONDS=120,            # never close a trade voluntarily before 2 minutes

    # ---- weekend rules (New York time) ------------------------------------
    FRIDAY_CLOSE_NY="17:00",         # when the market closes on Friday
    FRIDAY_NO_OPEN_HOURS=3,          # no new trades this many hours before Friday close
    FLATTEN_BEFORE_WEEKEND=True,
    WEEKEND_FLATTEN_NY="16:45",      # Friday time at which open trades are closed
    WEEK_OPEN_NY="18:00",            # Sunday time the market re-opens
    MONDAY_NO_OPEN_HOURS=3,          # no new trades in the first hours of the week
                                     # (blocks both Sun 18:00+3h and Mon 00:00+3h NY)

    # ---- news blackout (New York time, "YYYY-MM-DD HH:MM") ----------------
    NEWS_EVENTS_NY=[
        # "2026-12-04 08:30",        # example: Non-Farm Payrolls
    ],
    NEWS_BLOCK_BEFORE_MIN=20,        # no new trades from 20 min before ...
    NEWS_BLOCK_AFTER_MIN=10,         # ... until 10 min after each event
    NEWS_NO_CLOSE_WINDOW_MIN=6,      # no voluntary closes within +-6 min (firm rule: 5)
    NEWS_FLATTEN_BEFORE_MIN=10,      # close open trades 10 min before an event (0 = off)
)

# Instrument presets (INSTRUMENT_PRESET). BTCUSD: 1 lot = 1 BTC ($1 per $1 move),
# Goat Funded Trader crypto leverage 1:2. Check the symbol name and contract
# size in TradeLocker's instrument info before trading; change them here if
# they differ.
PRESETS = dict(
    BTCUSD=dict(SYMBOL="BTCUSD.X", VALUE_PER_POINT_PER_LOT=1.0, MIN_LOT=0.01, LOT_STEP=0.01,
                TICK_SIZE=0.01, MAX_LOT=1.0, LEVERAGE=2.0, MARKET_HOURS="24H_UTC"),
)


# =============================================================================
# 2. TIME HELPERS - New York time without needing extra libraries
# =============================================================================
def nth_sunday(year, month, n):
    d = dtm.date(year, month, 1)
    first = d + dtm.timedelta(days=(6 - d.weekday()) % 7)
    return first + dtm.timedelta(days=7 * (n - 1))


def ny_offset_hours(utc_dt):
    # New York's offset from UTC (-4 summer, -5 winter), US rules since 2007.
    y = utc_dt.year
    dst_start = dtm.datetime.combine(nth_sunday(y, 3, 2), dtm.time(7, 0))   # 2:00 EST
    dst_end = dtm.datetime.combine(nth_sunday(y, 11, 1), dtm.time(6, 0))    # 2:00 EDT
    return -4 if dst_start <= utc_dt < dst_end else -5


def utc_to_ny(utc_dt):
    return utc_dt + dtm.timedelta(hours=ny_offset_hours(utc_dt))


def to_utc(dt, data_tz):
    # Convert a bar timestamp in the data's clock to naive UTC.
    if dt.tzinfo is not None:
        off = dt.utcoffset() or dtm.timedelta(0)
        return (dt - off).replace(tzinfo=None)
    if data_tz in ("UTC", "utc", 0, None):
        return dt
    if data_tz in ("NY", "ny", "America/New_York"):
        guess = dt + dtm.timedelta(hours=5)
        return dt - dtm.timedelta(hours=ny_offset_hours(guess))
    return dt - dtm.timedelta(hours=float(data_tz))


def parse_hhmm(s):
    h, m = s.split(":")
    return dtm.time(int(h), int(m))


def trading_day_of(ny_dt):
    # The firm's trading day: it starts at 17:00 New York, so 17:00 Monday
    # already belongs to Tuesday.
    return (ny_dt + dtm.timedelta(hours=7)).date()


def quiet_log(msg):
    pass


# =============================================================================
# 3. PROP RISK GUARD
# =============================================================================
class PropRiskGuard(object):
    # Keeps the account inside the prop-firm rules.
    #
    # The strategy calls it like this:
    #     guard.update(now, equity, balance, has_position)  -> flatten reason or None
    #     guard.can_open(now, open_positions)               -> (True/False, reason)
    #     guard.size_position(entry, stop, equity)          -> (lots, explanation)
    #     guard.register_entry(now, direction, lots, entry, stop)
    #     guard.exit_allowed(now, forced)                   -> (True/False, reason)
    #     guard.register_exit(now, pnl)                     -> R multiple
    # `now` is the bar timestamp in the data's own clock (see DATA_TIMEZONE).

    FORCED_REASONS = ("TOTAL_STOP", "DAILY_STOP")   # may close before min hold time

    def __init__(self, settings=None, log=None):
        s = dict(SETTINGS)
        if settings:
            s.update(settings)
        self.s = s
        self.log = log if log is not None else quiet_log

        self.initial = float(s["INITIAL_BALANCE"])
        self.firm_floor = self.initial * (1 - s["FIRM_MAX_LOSS_PCT"] / 100.0)          # 22,500 on 25k
        self.total_floor = self.initial * (1 - s["INTERNAL_TOTAL_STOP_PCT"] / 100.0)   # 23,250 on 25k
        self.target_level = self.initial * (1 + (s["STEP_TARGET_PCT"] + s["TARGET_BUFFER_PCT"]) / 100.0)

        self.news_ny = sorted(dtm.datetime.strptime(x, "%Y-%m-%d %H:%M") for x in s["NEWS_EVENTS_NY"])
        self.friday_close = parse_hhmm(s["FRIDAY_CLOSE_NY"])
        self.weekend_flatten = parse_hhmm(s["WEEKEND_FLATTEN_NY"])
        self.week_open = parse_hhmm(s["WEEK_OPEN_NY"])

        self.day = None
        self.day_start_ref = self.initial
        self.entries_today = 0
        self.day_halted = False
        self.total_halted = False
        self.target_locked = False
        self.firm_breach = None          # text if a FIRM limit was ever crossed
        self.trading_days = set()
        self.open_trade = None           # dict with entry info
        self.last_lots = None
        self.last_was_loss = False
        self.loss_streak = 0             # losing trades in a row
        self.pause_days_left = 0         # trading days still to skip after a streak
        self.paused_today = False
        self.worst_day_pct = 0.0
        self.last_equity = self.initial

    # ---------------------------------------------------------------- helpers
    def ny(self, now):
        return utc_to_ny(to_utc(now, self.s["DATA_TIMEZONE"]))

    def day_loss_allowed(self, pct):
        # Money the day may lose. Uses the SMALLER of initial balance and
        # start-of-day reference, so it is never looser than either rule.
        return pct / 100.0 * min(self.initial, self.day_start_ref)

    @property
    def daily_floor(self):
        return self.day_start_ref - self.day_loss_allowed(self.s["INTERNAL_DAILY_STOP_PCT"])

    @property
    def firm_daily_floor(self):
        return self.day_start_ref - self.day_loss_allowed(self.s["FIRM_DAILY_DD_PCT"])

    def day_pnl(self, equity):
        return equity - self.day_start_ref

    # ------------------------------------------------------- per-bar update
    def update(self, now, equity, balance=None, has_position=False):
        # Call on every bar. Returns a reason string if open trades must be
        # closed now, otherwise None.
        balance = equity if balance is None else balance
        self.last_equity = equity
        ny = self.ny(now)
        day = trading_day_of(ny)
        if day != self.day:
            self.start_new_day(day, equity, balance)

        dd_pct = (equity - self.day_start_ref) / self.initial * 100.0
        self.worst_day_pct = min(self.worst_day_pct, dd_pct)

        # Firm limits (should never trigger: internal limits are tighter)
        if self.firm_breach is None:
            if equity <= self.firm_floor:
                self.firm_breach = "FIRM MAX LOSS crossed: equity {:.2f} <= {:.2f}".format(equity, self.firm_floor)
            elif equity <= self.firm_daily_floor:
                self.firm_breach = "FIRM DAILY DD crossed: equity {:.2f} <= {:.2f}".format(equity, self.firm_daily_floor)
            if self.firm_breach:
                self.log("!!! " + self.firm_breach)

        if not self.total_halted and equity <= self.total_floor:
            self.total_halted = True
            self.log("GUARD TOTAL_STOP: equity {:.2f} <= {:.2f}. Trading stopped for good.".format(equity, self.total_floor))
        if not self.day_halted and equity <= self.daily_floor:
            self.day_halted = True
            self.log("GUARD DAILY_STOP: equity {:.2f} <= {:.2f}. No more trades today.".format(equity, self.daily_floor))
        if self.s["USE_TARGET_LOCK"] and not self.target_locked and equity >= self.target_level:
            self.target_locked = True
            self.log("GUARD TARGET_LOCK: equity {:.2f} >= {:.2f}. Trading stopped. Trading days so far: {} (need 3).".format(
                equity, self.target_level, len(self.trading_days)))

        if not has_position:
            return None
        if self.total_halted:
            return "TOTAL_STOP"
        if self.day_halted:
            return "DAILY_STOP"
        if self.target_locked:
            return "TARGET_LOCK"
        if self.s["FLATTEN_BEFORE_WEEKEND"] and self.weekend_flatten_time(ny):
            return "WEEKEND"
        if self.news_flatten_time(ny):
            return "NEWS_FLATTEN"
        return None

    def start_new_day(self, day, equity, balance):
        if self.day is not None:
            self.log("DAY {} starts. Previous day P&L {:+.2f}".format(day, equity - self.day_start_ref))
        self.day = day
        # higher of balance and equity at 5 PM NY = stricter floor
        self.day_start_ref = max(balance, equity)
        self.entries_today = 0
        self.day_halted = False
        self.paused_today = self.pause_days_left > 0
        if self.paused_today:
            self.pause_days_left -= 1
            self.log("GUARD losing-streak pause: no new trades today ({} more day(s) after this)".format(
                self.pause_days_left))

    # ---------------------------------------------------------- time rules
    def weekend_flatten_time(self, ny):
        wd = ny.weekday()   # Mon=0 ... Fri=4, Sat=5, Sun=6
        if wd == 4 and ny.time() >= self.weekend_flatten:
            return True
        if wd == 5:
            return True
        if wd == 6 and ny.time() < self.week_open:
            return True
        return False

    def weekend_no_open(self, ny):
        wd, t = ny.weekday(), ny.time()
        fri_cutoff = (dtm.datetime.combine(ny.date(), self.friday_close)
                      - dtm.timedelta(hours=self.s["FRIDAY_NO_OPEN_HOURS"])).time()
        if wd == 4 and t >= fri_cutoff:
            return "FRIDAY_LAST_HOURS"
        if wd == 5:
            return "WEEKEND"
        if wd == 6:
            open_end = (dtm.datetime.combine(ny.date(), self.week_open)
                        + dtm.timedelta(hours=self.s["MONDAY_NO_OPEN_HOURS"]))
            if ny < open_end:
                return "WEEK_OPEN_FIRST_HOURS"
        if wd == 0 and t < dtm.time(min(23, int(self.s["MONDAY_NO_OPEN_HOURS"])), 0):
            return "MONDAY_FIRST_HOURS"
        return None

    def news_near(self, ny, before_min, after_min):
        for ev in self.news_ny:
            if ev - dtm.timedelta(minutes=before_min) <= ny <= ev + dtm.timedelta(minutes=after_min):
                return ev
        return None

    def news_flatten_time(self, ny):
        m = self.s["NEWS_FLATTEN_BEFORE_MIN"]
        if m <= 0:
            return False
        for ev in self.news_ny:
            if ev - dtm.timedelta(minutes=m) <= ny < ev:
                return True
        return False

    # ------------------------------------------------------------ entries
    def can_open(self, now, open_positions=0):
        # (True, "OK") or (False, reason).
        if self.total_halted:
            return False, "TOTAL_STOP"
        if self.target_locked:
            return False, "TARGET_LOCK"
        if self.day_halted:
            return False, "DAILY_STOP"
        if self.paused_today:
            return False, "LOSS_STREAK_PAUSE"
        if open_positions >= self.s["MAX_OPEN_POSITIONS"]:
            return False, "MAX_OPEN_POSITIONS"
        if self.entries_today >= self.s["MAX_ENTRIES_PER_DAY"]:
            return False, "MAX_ENTRIES_PER_DAY"
        ny = self.ny(now)
        wk = self.weekend_no_open(ny)
        if wk:
            return False, wk
        if self.s["FLATTEN_BEFORE_WEEKEND"] and self.weekend_flatten_time(ny):
            return False, "WEEKEND"
        before = max(self.s["NEWS_BLOCK_BEFORE_MIN"],
                     self.s["NEWS_FLATTEN_BEFORE_MIN"] + self.s["MIN_HOLD_SECONDS"] / 60.0)
        ev = self.news_near(ny, before, self.s["NEWS_BLOCK_AFTER_MIN"])
        if ev is not None:
            return False, "NEWS_BLACKOUT {}".format(ev.strftime("%Y-%m-%d %H:%M"))
        return True, "OK"

    def round_lots(self, lots):
        step = self.s["LOT_STEP"]
        n = math.floor(round(lots / step, 9))
        decimals = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0
        return round(n * step, decimals + 2)

    def size_position(self, entry, stop, equity):
        # Lots for a trade, or 0 with the reason. Never more than:
        # - fixed risk (RISK_PER_TRADE_PCT of INITIAL balance),
        # - what fits before the daily and total internal stops,
        # - the margin cap, MAX_LOT, and (after a loss) the previous lot size.
        s = self.s
        dist = abs(float(entry) - float(stop))
        vpp = float(s["VALUE_PER_POINT_PER_LOT"])
        if dist <= 0 or vpp <= 0:
            return 0.0, "invalid stop distance"
        risk_amt = s["RISK_PER_TRADE_PCT"] / 100.0 * self.initial
        room = min(equity - self.daily_floor, equity - self.total_floor)
        if room <= 0:
            return 0.0, "no room left before internal stop"
        allowed_loss = min(risk_amt, room / s["STOP_SLIPPAGE_BUFFER"])
        by_risk = allowed_loss / (dist * vpp)
        margin_per_lot = float(entry) * vpp / float(s["LEVERAGE"])
        by_margin = (s["MARGIN_CAP_PCT"] / 100.0 * equity) / margin_per_lot if margin_per_lot > 0 else by_risk
        caps = [("risk", by_risk), ("margin", by_margin), ("max_lot", float(s["MAX_LOT"]))]
        if s["NO_LOT_INCREASE_AFTER_LOSS"] and self.last_was_loss and self.last_lots:
            caps.append(("no_increase_after_loss", self.last_lots))
        limit_name, raw = caps[0]
        for cap_name, cap_value in caps:
            if cap_value < raw:
                limit_name, raw = cap_name, cap_value
        lots = self.round_lots(raw)
        why = "risk${:.2f} dist={:.2f} raw={:.4f} limited_by={} -> {} lots".format(
            allowed_loss, dist, raw, limit_name, lots)
        if lots < s["MIN_LOT"] - 1e-12:
            return 0.0, "below min lot ({})".format(why)
        return lots, why

    def margin_used(self, lots, price):
        return lots * price * self.s["VALUE_PER_POINT_PER_LOT"] / self.s["LEVERAGE"]

    def register_entry(self, now, direction, lots, entry, stop):
        risk = abs(entry - stop) * lots * self.s["VALUE_PER_POINT_PER_LOT"]
        self.open_trade = dict(time=to_utc(now, self.s["DATA_TIMEZONE"]), direction=direction,
                               lots=lots, entry=entry, stop=stop, risk=risk)
        self.entries_today += 1
        self.trading_days.add(self.day if self.day is not None else trading_day_of(self.ny(now)))
        self.last_lots = lots

    # -------------------------------------------------------------- exits
    def held_seconds(self, now):
        if not self.open_trade:
            return None
        return (to_utc(now, self.s["DATA_TIMEZONE"]) - self.open_trade["time"]).total_seconds()

    def exit_allowed(self, now, forced=False):
        # Voluntary exits wait for the minimum hold time and avoid the news
        # window. Forced exits (daily/total stop) are always allowed: a losing
        # trade closed early does not lose any profit.
        if forced:
            return True, "FORCED"
        held = self.held_seconds(now)
        if held is not None and held < self.s["MIN_HOLD_SECONDS"]:
            return False, "MIN_HOLD ({:.0f}s < {}s)".format(held, self.s["MIN_HOLD_SECONDS"])
        w = self.s["NEWS_NO_CLOSE_WINDOW_MIN"]
        ev = self.news_near(self.ny(now), w, w)
        if ev is not None:
            return False, "NEWS_NO_CLOSE {}".format(ev.strftime("%H:%M"))
        return True, "OK"

    def register_exit(self, now, pnl):
        # Returns the R multiple of the closed trade.
        r = None
        if self.open_trade and self.open_trade["risk"] > 0:
            r = pnl / self.open_trade["risk"]
        self.last_was_loss = pnl < 0
        self.loss_streak = self.loss_streak + 1 if pnl < 0 else 0
        n = int(self.s.get("PAUSE_AFTER_LOSSES", 0) or 0)
        if n > 0 and self.loss_streak >= n:
            self.paused_today = True
            self.pause_days_left = int(self.s.get("PAUSE_DAYS", 0) or 0)
            self.loss_streak = 0
            self.log("GUARD {} losses in a row: pausing for the rest of today and {} more trading day(s)".format(
                n, self.pause_days_left))
        self.open_trade = None
        return r

    # ------------------------------------------------------------ logging
    def state_str(self, equity=None):
        eq = self.last_equity if equity is None else equity
        flags = [n for n, on in (("DAY_HALT", self.day_halted), ("TOTAL_HALT", self.total_halted),
                                 ("TARGET_LOCK", self.target_locked),
                                 ("STREAK_PAUSE", self.paused_today)) if on]
        return ("day={} dayStart={:.2f} dayPnL={:+.2f} dailyRoom={:.2f} totalRoom={:.2f} "
                "entries={}/{} tradingDays={} flags={}").format(
            self.day, self.day_start_ref, eq - self.day_start_ref, eq - self.daily_floor,
            eq - self.total_floor, self.entries_today, self.s["MAX_ENTRIES_PER_DAY"],
            len(self.trading_days), ",".join(flags) or "none")


# =============================================================================
# 4. SMALL HELPERS
# =============================================================================
def tick_decimals(tick):
    d = 0
    while d < 8 and abs(round(tick, d) - tick) > 1e-12:
        d += 1
    return d


def round_to_tick(price, tick, mode):
    # mode "down", "up" or "nearest". Returns a clean multiple of the tick.
    n = round(price / tick, 6)
    if mode == "up":
        k = math.ceil(n)
    elif mode == "down":
        k = math.floor(n)
    else:
        k = math.floor(n + 0.5)
    return round(k * tick, tick_decimals(tick))


def percentile(values, pct):
    # Linear-interpolation percentile (same as numpy's default).
    v = sorted(values)
    if not v:
        return None
    pos = (len(v) - 1) * pct / 100.0
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def minutes_of(t):
    return t.hour * 60 + t.minute


class SeededCoin(object):
    # Tiny deterministic random generator (linear congruential), so the
    # RANDOM_DIRECTION test is repeatable and needs no extra imports.

    def __init__(self, seed):
        self.state = int(seed) % 2147483648

    def flip(self):
        self.state = (1103515245 * self.state + 12345) % 2147483648
        return 1 if (self.state >> 16) & 1 else -1


class DailyATR(object):
    # ATR over completed firm trading days (17:00 NY to 17:00 NY), built from
    # the intraday bars. Simple average of the last N true ranges.

    def __init__(self, period):
        self.period = int(period)
        self.trs = []
        self.atr_pcts = []
        self.day = None
        self.high = None
        self.low = None
        self.close = None
        self.prev_close = None

    def update(self, day, high, low, close):
        if day != self.day:
            if self.day is not None:
                self.finish_day()
            self.day = day
            self.high = high
            self.low = low
        else:
            self.high = max(self.high, high)
            self.low = min(self.low, low)
        self.close = close

    def finish_day(self):
        tr = self.high - self.low
        if self.prev_close is not None:
            tr = max(tr, abs(self.high - self.prev_close), abs(self.low - self.prev_close))
        self.trs.append(tr)
        if len(self.trs) > self.period:
            self.trs.pop(0)
        self.prev_close = self.close
        v = self.value()
        if v is not None and self.close:
            self.atr_pcts.append(100.0 * v / self.close)
            if len(self.atr_pcts) > 400:
                self.atr_pcts.pop(0)

    def value(self):
        if len(self.trs) < self.period:
            return None
        return sum(self.trs) / len(self.trs)

    def vol_ok(self, lookback, min_history, fallback_pct):
        # True when the latest ATR % of price is at least its median over the
        # last `lookback` days (or the fixed fallback while history is short).
        # Returns (ok, current %, threshold %).
        if not self.atr_pcts:
            return False, None, None
        now = self.atr_pcts[-1]
        hist = self.atr_pcts[-int(lookback):]
        if len(hist) >= int(min_history):
            thr = percentile(hist, 50.0)
        else:
            thr = float(fallback_pct)
        return now >= thr, now, thr


# =============================================================================
# 5. THE STRATEGY STUDIO RUNS
# =============================================================================
class TLPropBot(bt.Strategy):
    # Every non-list setting becomes a Studio parameter input.
    params = tuple([(k, SETTINGS[k]) for k in SETTINGS if not isinstance(SETTINGS[k], list)])

    # ------------------------------------------------------------ setup
    def __init__(self):
        self.ny_now = None                 # set before anything can call self.log()
        self.config_error = None
        self.config_error_reported = False
        # Read every Studio parameter input (written out one by one because
        # Studio's security checks block reading them in a loop).
        p = self.p
        cfg = dict(SETTINGS)
        cfg["STRATEGY"] = p.STRATEGY
        cfg["INITIAL_BALANCE"] = p.INITIAL_BALANCE
        cfg["STEP_TARGET_PCT"] = p.STEP_TARGET_PCT
        cfg["USE_TARGET_LOCK"] = p.USE_TARGET_LOCK
        cfg["TARGET_BUFFER_PCT"] = p.TARGET_BUFFER_PCT
        cfg["FIRM_DAILY_DD_PCT"] = p.FIRM_DAILY_DD_PCT
        cfg["FIRM_MAX_LOSS_PCT"] = p.FIRM_MAX_LOSS_PCT
        cfg["INTERNAL_DAILY_STOP_PCT"] = p.INTERNAL_DAILY_STOP_PCT
        cfg["INTERNAL_TOTAL_STOP_PCT"] = p.INTERNAL_TOTAL_STOP_PCT
        cfg["RISK_PER_TRADE_PCT"] = p.RISK_PER_TRADE_PCT
        cfg["MAX_OPEN_POSITIONS"] = p.MAX_OPEN_POSITIONS
        cfg["MAX_ENTRIES_PER_DAY"] = p.MAX_ENTRIES_PER_DAY
        cfg["STOP_SLIPPAGE_BUFFER"] = p.STOP_SLIPPAGE_BUFFER
        cfg["NO_LOT_INCREASE_AFTER_LOSS"] = p.NO_LOT_INCREASE_AFTER_LOSS
        cfg["PAUSE_AFTER_LOSSES"] = p.PAUSE_AFTER_LOSSES
        cfg["PAUSE_DAYS"] = p.PAUSE_DAYS
        cfg["SYMBOL"] = p.SYMBOL
        cfg["VALUE_PER_POINT_PER_LOT"] = p.VALUE_PER_POINT_PER_LOT
        cfg["MIN_LOT"] = p.MIN_LOT
        cfg["LOT_STEP"] = p.LOT_STEP
        cfg["TICK_SIZE"] = p.TICK_SIZE
        cfg["MAX_LOT"] = p.MAX_LOT
        cfg["LEVERAGE"] = p.LEVERAGE
        cfg["MARGIN_CAP_PCT"] = p.MARGIN_CAP_PCT
        cfg["SESSION_START_NY"] = p.SESSION_START_NY
        cfg["SESSION_END_NY"] = p.SESSION_END_NY
        cfg["NO_ENTRY_FIRST_MIN"] = p.NO_ENTRY_FIRST_MIN
        cfg["LAST_ENTRY_NY"] = p.LAST_ENTRY_NY
        cfg["RSI_PERIOD"] = p.RSI_PERIOD
        cfg["RSI_LONG_ENTRY"] = p.RSI_LONG_ENTRY
        cfg["RSI_SHORT_ENTRY"] = p.RSI_SHORT_ENTRY
        cfg["RSI_LONG_EXIT"] = p.RSI_LONG_EXIT
        cfg["RSI_SHORT_EXIT"] = p.RSI_SHORT_EXIT
        cfg["TREND_EMA"] = p.TREND_EMA
        cfg["USE_SLOW_TREND"] = p.USE_SLOW_TREND
        cfg["SLOW_TREND_EMA"] = p.SLOW_TREND_EMA
        cfg["EXIT_EMA"] = p.EXIT_EMA
        cfg["ATR_PERIOD"] = p.ATR_PERIOD
        cfg["STOP_ATR_MULT"] = p.STOP_ATR_MULT
        cfg["TIME_STOP_BARS"] = p.TIME_STOP_BARS
        cfg["ORB_MINUTES"] = p.ORB_MINUTES
        cfg["ORB_STOP_MODE"] = p.ORB_STOP_MODE
        cfg["ORB_STOP_ATR_FRAC"] = p.ORB_STOP_ATR_FRAC
        cfg["ORB_DAILY_ATR_DAYS"] = p.ORB_DAILY_ATR_DAYS
        cfg["ORB_TARGET_R"] = p.ORB_TARGET_R
        cfg["ORB_DOJI_BODY_PCT"] = p.ORB_DOJI_BODY_PCT
        cfg["ORB_RANGE_LOOKBACK"] = p.ORB_RANGE_LOOKBACK
        cfg["ORB_RANGE_MIN_PCTL"] = p.ORB_RANGE_MIN_PCTL
        cfg["ORB_RANGE_MAX_PCTL"] = p.ORB_RANGE_MAX_PCTL
        cfg["ORB_ENTRY_OFFSET_TICKS"] = p.ORB_ENTRY_OFFSET_TICKS
        cfg["ORB_VOL_FILTER"] = p.ORB_VOL_FILTER
        cfg["ORB_VOL_LOOKBACK_DAYS"] = p.ORB_VOL_LOOKBACK_DAYS
        cfg["ORB_VOL_MIN_HISTORY"] = p.ORB_VOL_MIN_HISTORY
        cfg["ORB_VOL_FALLBACK_ATR_PCT"] = p.ORB_VOL_FALLBACK_ATR_PCT
        cfg["RANDOM_DIRECTION"] = p.RANDOM_DIRECTION
        cfg["RANDOM_SEED"] = p.RANDOM_SEED
        cfg["SR_PIVOT_BARS"] = p.SR_PIVOT_BARS
        cfg["SR_LOOKBACK_BARS"] = p.SR_LOOKBACK_BARS
        cfg["SR_USE_PREV_DAY"] = p.SR_USE_PREV_DAY
        cfg["SR_ZONE_ATR"] = p.SR_ZONE_ATR
        cfg["SR_MAX_PIERCE_ATR"] = p.SR_MAX_PIERCE_ATR
        cfg["SR_STOP_ATR"] = p.SR_STOP_ATR
        cfg["SR_MIN_RR"] = p.SR_MIN_RR
        cfg["SR_MAX_RR"] = p.SR_MAX_RR
        cfg["SR_TREND_FILTER"] = p.SR_TREND_FILTER
        cfg["SCALP_RISK_PCT"] = p.SCALP_RISK_PCT
        cfg["SCALP_MAX_ENTRIES_PER_DAY"] = p.SCALP_MAX_ENTRIES_PER_DAY
        cfg["SCALP_FAST_EMA"] = p.SCALP_FAST_EMA
        cfg["SCALP_SLOW_EMA"] = p.SCALP_SLOW_EMA
        cfg["SCALP_STOP_ATR"] = p.SCALP_STOP_ATR
        cfg["SCALP_MIN_STOP_PCT"] = p.SCALP_MIN_STOP_PCT
        cfg["SCALP_TARGET_R"] = p.SCALP_TARGET_R
        cfg["SCALP_MAX_HOLD_MIN"] = p.SCALP_MAX_HOLD_MIN
        cfg["SCALP_COOLDOWN_MIN"] = p.SCALP_COOLDOWN_MIN
        cfg["BAR_TIMESTAMP"] = p.BAR_TIMESTAMP
        cfg["BAR_MINUTES"] = p.BAR_MINUTES
        cfg["VERBOSE"] = p.VERBOSE
        cfg["DATA_TIMEZONE"] = p.DATA_TIMEZONE
        cfg["MIN_HOLD_SECONDS"] = p.MIN_HOLD_SECONDS
        cfg["FRIDAY_CLOSE_NY"] = p.FRIDAY_CLOSE_NY
        cfg["FRIDAY_NO_OPEN_HOURS"] = p.FRIDAY_NO_OPEN_HOURS
        cfg["FLATTEN_BEFORE_WEEKEND"] = p.FLATTEN_BEFORE_WEEKEND
        cfg["WEEKEND_FLATTEN_NY"] = p.WEEKEND_FLATTEN_NY
        cfg["WEEK_OPEN_NY"] = p.WEEK_OPEN_NY
        cfg["MONDAY_NO_OPEN_HOURS"] = p.MONDAY_NO_OPEN_HOURS
        cfg["NEWS_BLOCK_BEFORE_MIN"] = p.NEWS_BLOCK_BEFORE_MIN
        cfg["NEWS_BLOCK_AFTER_MIN"] = p.NEWS_BLOCK_AFTER_MIN
        cfg["NEWS_NO_CLOSE_WINDOW_MIN"] = p.NEWS_NO_CLOSE_WINDOW_MIN
        cfg["NEWS_FLATTEN_BEFORE_MIN"] = p.NEWS_FLATTEN_BEFORE_MIN
        cfg["INSTRUMENT_PRESET"] = p.INSTRUMENT_PRESET
        cfg["MARKET_HOURS"] = p.MARKET_HOURS
        cfg["LAST_ENTRY_UTC"] = p.LAST_ENTRY_UTC
        cfg["DAY_FLATTEN_UTC"] = p.DAY_FLATTEN_UTC
        preset = str(cfg["INSTRUMENT_PRESET"]).upper()
        if preset:
            if preset not in PRESETS:
                print("[BOT] CONFIG ERROR: unknown INSTRUMENT_PRESET " + preset)
            else:
                cfg.update(PRESETS[preset])
        cfg["NOISE_LOOKBACK_DAYS"] = p.NOISE_LOOKBACK_DAYS
        cfg["NOISE_BAND_MULT"] = p.NOISE_BAND_MULT
        cfg["NOISE_CHECK_MIN"] = p.NOISE_CHECK_MIN
        cfg["NOISE_MIN_STOP_PCT"] = p.NOISE_MIN_STOP_PCT
        cfg["NOISE_TRAIL"] = p.NOISE_TRAIL
        cfg["VWAPMR_RISK_PCT"] = p.VWAPMR_RISK_PCT
        cfg["VWAPMR_MAX_ENTRIES_PER_DAY"] = p.VWAPMR_MAX_ENTRIES_PER_DAY
        cfg["VWAPMR_BAND_SD"] = p.VWAPMR_BAND_SD
        cfg["VWAPMR_MIN_SESSION_BARS"] = p.VWAPMR_MIN_SESSION_BARS
        cfg["VWAPMR_STOP_ATR"] = p.VWAPMR_STOP_ATR
        cfg["VWAPMR_MIN_STOP_PCT"] = p.VWAPMR_MIN_STOP_PCT
        cfg["VWAPMR_MIN_RR"] = p.VWAPMR_MIN_RR
        cfg["VWAPMR_MAX_HOLD_MIN"] = p.VWAPMR_MAX_HOLD_MIN
        cfg["VWAPMR_COOLDOWN_MIN"] = p.VWAPMR_COOLDOWN_MIN
        self.mode = str(cfg["STRATEGY"]).upper()
        if self.mode == "SCALP":
            cfg["RISK_PER_TRADE_PCT"] = cfg["SCALP_RISK_PCT"]
            cfg["MAX_ENTRIES_PER_DAY"] = cfg["SCALP_MAX_ENTRIES_PER_DAY"]
        elif self.mode == "VWAPMR":
            cfg["RISK_PER_TRADE_PCT"] = cfg["VWAPMR_RISK_PCT"]
            cfg["MAX_ENTRIES_PER_DAY"] = cfg["VWAPMR_MAX_ENTRIES_PER_DAY"]
        self.cfg = cfg
        self.guard = PropRiskGuard(cfg, log=self.log)
        self.tick = float(cfg["TICK_SIZE"])

        if cfg["BAR_MINUTES"]:
            self.bar_minutes = int(cfg["BAR_MINUTES"])
        elif self.data.p.timeframe == bt.TimeFrame.Minutes:
            self.bar_minutes = int(self.data.p.compression)
        else:
            self.bar_minutes = 60 * int(self.data.p.compression)
        # Orders go to the LAST data feed. In Studio there is one feed, so this
        # is the chart itself. The research harness adds a 1-minute feed here so
        # stops and entries are checked every minute, like a live broker does.
        self.exec_data = self.datas[-1]
        self.exec_minutes = self.bar_minutes
        if len(self.datas) > 1:
            self.exec_minutes = int(self.exec_data.p.compression)
        self.signal_len = 0
        self.market_24h = str(cfg["MARKET_HOURS"]).upper() == "24H_UTC"
        if self.market_24h:
            self.session_start = 0
            self.session_end = minutes_of(parse_hhmm(cfg["DAY_FLATTEN_UTC"]))
            self.last_entry = minutes_of(parse_hhmm(cfg["LAST_ENTRY_UTC"]))
        else:
            self.session_start = minutes_of(parse_hhmm(cfg["SESSION_START_NY"]))
            self.session_end = minutes_of(parse_hhmm(cfg["SESSION_END_NY"]))
            self.last_entry = minutes_of(parse_hhmm(cfg["LAST_ENTRY_NY"]))

        if self.mode == "RSI2":
            c = self.data.close
            self.rsi = bt.indicators.RSI(c, period=int(cfg["RSI_PERIOD"]), safediv=True)
            self.ema_trend = bt.indicators.EMA(c, period=int(cfg["TREND_EMA"]))
            self.ema_exit = bt.indicators.EMA(c, period=int(cfg["EXIT_EMA"]))
            self.atr = bt.indicators.ATR(self.data, period=int(cfg["ATR_PERIOD"]))
            self.ema_slow = None
            if cfg["USE_SLOW_TREND"]:
                self.ema_slow = bt.indicators.EMA(c, period=int(cfg["SLOW_TREND_EMA"]))
        elif self.mode == "SR":
            self.atr = bt.indicators.ATR(self.data, period=int(cfg["ATR_PERIOD"]))
            self.ema_trend = None
            if cfg["SR_TREND_FILTER"]:
                self.ema_trend = bt.indicators.EMA(self.data.close, period=int(cfg["TREND_EMA"]))
            self.pivot_highs = []         # [bar number, price]
            self.pivot_lows = []
            self.sr_day = None
            self.sr_day_high = None
            self.sr_day_low = None
            self.prev_day_high = None
            self.prev_day_low = None
            self.coin = SeededCoin(cfg["RANDOM_SEED"])
        elif self.mode == "ORB":
            self.daily_atr = DailyATR(cfg["ORB_DAILY_ATR_DAYS"])
            self.orb_ranges = []          # past opening-range sizes (points)
            self.orb_today = None         # today's opening range info
            self.orb_done_day = None      # firm day on which ORB already traded/decided
            self.coin = SeededCoin(cfg["RANDOM_SEED"])
            if self.bar_minutes > int(cfg["ORB_MINUTES"]) or int(cfg["ORB_MINUTES"]) % self.bar_minutes:
                self.log("CONFIG ERROR: ORB needs bars of " + str(cfg["ORB_MINUTES"])
                         + " minutes or a divisor of it; data has " + str(self.bar_minutes))
        elif self.mode == "SCALP":
            c = self.data.close
            self.ema_fast = bt.indicators.EMA(c, period=int(cfg["SCALP_FAST_EMA"]))
            self.ema_slow = bt.indicators.EMA(c, period=int(cfg["SCALP_SLOW_EMA"]))
            self.atr = bt.indicators.ATR(self.data, period=int(cfg["ATR_PERIOD"]))
            self.coin = SeededCoin(cfg["RANDOM_SEED"])
            if self.bar_minutes > 5:
                self.log("CONFIG WARNING: SCALP is designed for 1-minute bars; data has "
                         + str(self.bar_minutes))
        elif self.mode == "NOISE":
            self.coin = SeededCoin(cfg["RANDOM_SEED"])
            self.noise_hist = []          # list of {minute of session: abs move from open}
            if int(cfg["NOISE_CHECK_MIN"]) % self.bar_minutes:
                self.log("CONFIG ERROR: NOISE_CHECK_MIN must be a multiple of the bar size")
        elif self.mode == "VWAPMR":
            self.atr = bt.indicators.ATR(self.data, period=int(cfg["ATR_PERIOD"]))
            self.coin = SeededCoin(cfg["RANDOM_SEED"])
            if self.bar_minutes > 5:
                self.log("CONFIG WARNING: VWAPMR is designed for 1-minute bars; data has "
                         + str(self.bar_minutes))
        else:
            self.log("CONFIG ERROR: STRATEGY must be RSI2, ORB, SR, SCALP, NOISE or VWAPMR, got " + self.mode)
        # session VWAP state (NOISE, VWAPMR)
        self.sess_date = None
        self.sess_open = None
        self.sess_n = 0
        self.sess_sum = 0.0
        self.sess_sumsq = 0.0
        self.sess_moves = {}
        self.sess_last_close = None
        self.prev_sess_close = None

        # order / trade state
        self.entry_order = None
        self.stop_order = None
        self.target_order = None
        self.close_order = None
        self.trade_info = None            # dict for the trade in progress
        self.balance = float(cfg["INITIAL_BALANCE"])
        self.trade_records = []           # read by the research harness
        self.day_stats = {}
        self.deferred_logged = None
        self.last_exit_time = None        # for SCALP_COOLDOWN_MIN
        self.now = None
        self.ny_now = None

    # ------------------------------------------------------------ logging
    def log(self, msg):
        if msg.startswith("CONFIG ERROR") and self.config_error is None:
            self.config_error = msg
        if not self.cfg["VERBOSE"] and not msg.startswith(("ENTRY", "EXIT", "GUARD", "!!!", "CONFIG", "SUMMARY")):
            return
        stamp = self.ny_now.strftime("%Y-%m-%d %H:%M NY") if self.ny_now is not None else "----"
        print("[BOT] " + stamp + " | " + msg)

    # ------------------------------------------------------------ time
    def bar_end(self):
        # Bar END time in the data's clock, rounded to the minute.
        dt = self.data.datetime.datetime(0)
        dt = (dt + dtm.timedelta(seconds=30)).replace(second=0, microsecond=0)
        if self.cfg["BAR_TIMESTAMP"] == "open":
            dt = dt + dtm.timedelta(minutes=self.bar_minutes)
        return dt

    def exec_bar_end(self):
        # Bar END time of the feed orders execute on (same as bar_end in Studio).
        dt = self.exec_data.datetime.datetime(0)
        dt = (dt + dtm.timedelta(seconds=30)).replace(second=0, microsecond=0)
        if self.cfg["BAR_TIMESTAMP"] == "open":
            dt = dt + dtm.timedelta(minutes=self.exec_minutes)
        return dt

    # ------------------------------------------------------------ main loop
    def next(self):
        if self.config_error is not None:
            if not self.config_error_reported:
                self.config_error_reported = True
                print("[BOT] " + self.config_error + " -> the bot will NOT trade. Fix the chart/settings and restart.")
            return
        if len(self.data) == self.signal_len:
            return                                  # only the execution feed moved
        self.signal_len = len(self.data)
        self.now = self.bar_end()
        self.ny_now = self.guard.ny(self.now)
        equity = self.broker.getvalue()
        pos = self.getposition(self.exec_data).size
        reason = self.guard.update(self.now, equity, self.balance, has_position=(pos != 0))
        self.track_day(equity)

        if self.mode == "ORB":
            self.orb_update_bar()
        elif self.mode == "SR":
            self.sr_update_bar()
        if self.mode in ("NOISE", "VWAPMR"):
            self.session_update_bar()

        if self.close_order is not None:
            return                                  # waiting for an exit to fill
        if pos != 0 and self.trade_info is not None:
            self.manage_position(reason)
        elif pos != 0:
            # a position we do not know about: close it (should never happen)
            self.log("!!! untracked position size " + str(pos) + ": closing it")
            self.close_order = self.close(data=self.exec_data)
        elif self.entry_order is not None:
            self.manage_pending_entry()
        else:
            if self.mode == "RSI2":
                self.rsi2_entry()
            elif self.mode == "ORB":
                self.orb_entry()
            elif self.mode == "SR":
                self.sr_entry()
            elif self.mode == "SCALP":
                self.scalp_entry()
            elif self.mode == "NOISE":
                self.noise_entry()
            elif self.mode == "VWAPMR":
                self.vwapmr_entry()

    def track_day(self, equity):
        d = self.guard.day
        st = self.day_stats.get(d)
        if st is None:
            st = {"start": self.guard.day_start_ref, "low": equity, "end": equity}
            self.day_stats[d] = st
        st["low"] = min(st["low"], equity)
        st["end"] = equity

    def clock(self):
        # The clock the trading day is defined in: New York (indices) or UTC (crypto).
        if self.market_24h:
            return to_utc(self.now, self.cfg["DATA_TIMEZONE"])
        return self.ny_now

    def minutes_now(self):
        return minutes_of(self.clock().time())

    def in_entry_window(self):
        # RSI2: never in the first NO_ENTRY_FIRST_MIN minutes.
        # ORB: as soon as the opening-range candle has closed.
        m = self.minutes_now()
        if self.mode == "ORB":
            first = self.session_start + int(self.cfg["ORB_MINUTES"])
        else:
            first = self.session_start + int(self.cfg["NO_ENTRY_FIRST_MIN"])
        return (self.clock().weekday() < 5
                and m >= first
                and m <= self.last_entry
                and m + self.bar_minutes < self.session_end)

    def session_exit_due(self):
        m = self.minutes_now()
        return m + self.bar_minutes >= self.session_end or m < self.session_start

    # ------------------------------------------------------------ entries
    def rsi2_entry(self):
        if not self.in_entry_window():
            return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        c = self.data.close[0]
        up = c > self.ema_trend[0]
        down = c < self.ema_trend[0]
        if self.ema_slow is not None:
            up = up and c > self.ema_slow[0]
            down = down and c < self.ema_slow[0]
        direction = 0
        if up and self.rsi[0] < self.cfg["RSI_LONG_ENTRY"]:
            direction = 1
        elif down and self.rsi[0] > self.cfg["RSI_SHORT_ENTRY"]:
            direction = -1
        if direction == 0:
            return
        dist = self.cfg["STOP_ATR_MULT"] * self.atr[0]
        if direction > 0:
            stop = round_to_tick(c - dist, self.tick, "down")
        else:
            stop = round_to_tick(c + dist, self.tick, "up")
        self.submit_entry(direction, None, stop, c, "RSI2 rsi=" + str(round(self.rsi[0], 1)))

    def sr_update_bar(self):
        # Track swing levels and the previous day's high/low.
        d = self.data
        day = self.guard.day
        if day != self.sr_day:
            if self.sr_day is not None:
                self.prev_day_high = self.sr_day_high
                self.prev_day_low = self.sr_day_low
            self.sr_day = day
            self.sr_day_high = d.high[0]
            self.sr_day_low = d.low[0]
        else:
            self.sr_day_high = max(self.sr_day_high, d.high[0])
            self.sr_day_low = min(self.sr_day_low, d.low[0])
        k = int(self.cfg["SR_PIVOT_BARS"])
        if len(d) < 2 * k + 1:
            return
        mid_h = d.high[-k]
        mid_l = d.low[-k]
        is_high = True
        is_low = True
        for j in range(1, k + 1):
            if not (mid_h > d.high[-k - j] and mid_h > d.high[-k + j]):
                is_high = False
            if not (mid_l < d.low[-k - j] and mid_l < d.low[-k + j]):
                is_low = False
        n = len(d) - k
        if is_high:
            self.pivot_highs.append([n, mid_h])
        if is_low:
            self.pivot_lows.append([n, mid_l])
        oldest = len(d) - int(self.cfg["SR_LOOKBACK_BARS"])
        self.pivot_highs = [p for p in self.pivot_highs if p[0] >= oldest]
        self.pivot_lows = [p for p in self.pivot_lows if p[0] >= oldest]

    def sr_levels(self):
        levels = [p[1] for p in self.pivot_highs] + [p[1] for p in self.pivot_lows]
        if self.cfg["SR_USE_PREV_DAY"] and self.prev_day_high is not None:
            levels.append(self.prev_day_high)
            levels.append(self.prev_day_low)
        return levels

    def sr_entry(self):
        if not self.in_entry_window():
            return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        d = self.data
        atr = self.atr[0]
        if atr <= 0 or len(d) < 2:
            return
        o, h, lo, c, prev_c = d.open[0], d.high[0], d.low[0], d.close[0], d.close[-1]
        zone = self.cfg["SR_ZONE_ATR"] * atr
        pierce = self.cfg["SR_MAX_PIERCE_ATR"] * atr
        levels = self.sr_levels()
        direction = 0
        level = None
        # support test: came from above, low reached the level, closed back above as an up-bar
        for L in levels:
            if prev_c > L and c > L and c > o and lo <= L + zone and lo >= L - pierce:
                if level is None or L > level:
                    direction, level = 1, L
        if direction == 0:
            for L in levels:
                if prev_c < L and c < L and c < o and h >= L - zone and h <= L + pierce:
                    if level is None or L < level:
                        direction, level = -1, L
        if direction == 0:
            return
        if self.ema_trend is not None:
            if (direction > 0 and c < self.ema_trend[0]) or (direction < 0 and c > self.ema_trend[0]):
                return
        stop_dist = self.cfg["SR_STOP_ATR"] * atr
        if direction > 0:
            stop = round_to_tick(lo - stop_dist, self.tick, "down")
            risk = c - stop
            above = [L for L in levels if L > c + 0.25 * risk]
            target = min(above) if above else c + self.cfg["SR_MAX_RR"] * risk
            target = min(target, c + self.cfg["SR_MAX_RR"] * risk)
            reward = target - c
        else:
            stop = round_to_tick(h + stop_dist, self.tick, "up")
            risk = stop - c
            below = [L for L in levels if L < c - 0.25 * risk]
            target = max(below) if below else c - self.cfg["SR_MAX_RR"] * risk
            target = max(target, c - self.cfg["SR_MAX_RR"] * risk)
            reward = c - target
        if risk <= 0 or reward < self.cfg["SR_MIN_RR"] * risk:
            return
        label = "SR level {:.2f}".format(level)
        if self.cfg["RANDOM_DIRECTION"]:
            # same moment, same stop and target distances, random side
            if self.coin.flip() != direction:
                direction = -direction
                if direction > 0:
                    stop = round_to_tick(c - risk, self.tick, "down")
                    target = c + reward
                else:
                    stop = round_to_tick(c + risk, self.tick, "up")
                    target = c - reward
            label = "SR RANDOM"
        self.submit_entry(direction, None, stop, c, label, target=target)

    # ------------------------------------------------------------ session VWAP / noise area
    def session_update_bar(self):
        # Bars inside the cash session only. m = minutes from the open to this bar's end.
        m = self.minutes_now() - self.session_start
        d = self.data
        if self.clock().weekday() >= 5 or m <= 0 or m > self.session_end - self.session_start:
            return
        today = self.clock().date()
        if today != self.sess_date:
            if self.sess_date is not None and self.sess_n > 0:
                self.prev_sess_close = self.sess_last_close
                if self.mode == "NOISE":
                    self.noise_hist.append(self.sess_moves)
                    self.noise_hist = self.noise_hist[-int(self.cfg["NOISE_LOOKBACK_DAYS"]):]
            self.sess_date = today
            self.sess_open = d.open[0] if m <= self.bar_minutes else None
            self.sess_n = 0
            self.sess_sum = 0.0
            self.sess_sumsq = 0.0
            self.sess_moves = {}
        if self.sess_open is None:
            return                     # joined mid-session: wait for the next day
        tp = (d.high[0] + d.low[0] + d.close[0]) / 3.0
        self.sess_n += 1
        self.sess_sum += tp
        self.sess_sumsq += tp * tp
        self.sess_last_close = d.close[0]
        self.sess_moves[m] = abs(d.close[0] / self.sess_open - 1.0)

    def session_vwap(self):
        if self.sess_open is None or self.sess_n == 0 or self.sess_date != self.clock().date():
            return None, None
        mean = self.sess_sum / self.sess_n
        var = max(0.0, self.sess_sumsq / self.sess_n - mean * mean)
        return mean, math.sqrt(var)

    def noise_bands(self):
        # (upper, lower) for the current minute of the session, or None.
        m = self.minutes_now() - self.session_start
        need = int(self.cfg["NOISE_LOOKBACK_DAYS"])
        if self.sess_open is None or self.prev_sess_close is None or len(self.noise_hist) < need:
            return None
        vals = [h[m] for h in self.noise_hist if m in h]
        if len(vals) < need:
            return None
        sigma = self.cfg["NOISE_BAND_MULT"] * sum(vals) / len(vals)
        upper = max(self.sess_open, self.prev_sess_close) * (1.0 + sigma)
        lower = min(self.sess_open, self.prev_sess_close) * (1.0 - sigma)
        return upper, lower

    def noise_trailing(self):
        return bool(self.cfg["NOISE_TRAIL"]) and not self.cfg["RANDOM_DIRECTION"]

    def noise_check_time(self):
        m = self.minutes_now() - self.session_start
        return m > 0 and m % int(self.cfg["NOISE_CHECK_MIN"]) == 0

    def noise_trail_level(self, direction):
        bands = self.noise_bands()
        vwap, sd = self.session_vwap()
        if bands is None or vwap is None:
            return None
        return max(bands[0], vwap) if direction > 0 else min(bands[1], vwap)

    def noise_entry(self):
        if not self.in_entry_window() or not self.noise_check_time():
            return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        bands = self.noise_bands()
        vwap, sd = self.session_vwap()
        if bands is None or vwap is None:
            return
        upper, lower = bands
        c = self.data.close[0]
        direction = 0
        if c > upper and c > vwap:
            direction = 1
        elif c < lower and c < vwap:
            direction = -1
        if direction == 0:
            return
        min_dist = c * self.cfg["NOISE_MIN_STOP_PCT"] / 100.0
        level = max(upper, vwap) if direction > 0 else min(lower, vwap)
        dist = max(abs(c - level), min_dist)
        label = "NOISE"
        if self.cfg["RANDOM_DIRECTION"]:
            direction = self.coin.flip()
            label = "NOISE RANDOM"
        if direction > 0:
            stop = round_to_tick(c - dist, self.tick, "down")
        else:
            stop = round_to_tick(c + dist, self.tick, "up")
        self.submit_entry(direction, None, stop, c, label)

    def noise_trail(self, t):
        # At each check time, move the stop to the trailing level if that is tighter.
        if not t["filled"] or not self.noise_check_time() or not self.noise_trailing():
            return
        level = self.noise_trail_level(t["direction"])
        if level is None:
            return
        c = self.data.close[0]
        if t["direction"] > 0:
            new = round_to_tick(level, self.tick, "down")
            if new <= t["stop"] or new >= c:
                return
        else:
            new = round_to_tick(level, self.tick, "up")
            if new >= t["stop"] or new <= c:
                return
        if self.stop_order is not None and self.stop_order.alive():
            self.cancel(self.stop_order)
        if t["direction"] > 0:
            self.stop_order = self.sell(data=self.exec_data, size=t["lots"], exectype=bt.Order.Stop, price=new)
        else:
            self.stop_order = self.buy(data=self.exec_data, size=t["lots"], exectype=bt.Order.Stop, price=new)
        self.log("TRAIL stop {:.2f} -> {:.2f}".format(t["stop"], new))
        t["stop"] = new

    def vwapmr_entry(self):
        if not self.in_entry_window():
            return
        if self.last_exit_time is not None:
            if (self.now - self.last_exit_time).total_seconds() < 60 * self.cfg["VWAPMR_COOLDOWN_MIN"]:
                return
        if self.sess_n < int(self.cfg["VWAPMR_MIN_SESSION_BARS"]) or len(self.data) < 2:
            return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        vwap, sd = self.session_vwap()
        atr = self.atr[0]
        if vwap is None or sd <= 0 or atr <= 0:
            return
        d = self.data
        k = self.cfg["VWAPMR_BAND_SD"]
        lo_band, hi_band = vwap - k * sd, vwap + k * sd
        o, h, lo, c = d.open[0], d.high[0], d.low[0], d.close[0]
        direction = 0
        if min(d.low[-1], lo) < lo_band and c > lo_band and c > o and c < vwap:
            direction = 1
            extreme = min(d.low[-1], lo)
        elif max(d.high[-1], h) > hi_band and c < hi_band and c < o and c > vwap:
            direction = -1
            extreme = max(d.high[-1], h)
        if direction == 0:
            return
        min_dist = c * self.cfg["VWAPMR_MIN_STOP_PCT"] / 100.0
        if direction > 0:
            risk = max(c - (extreme - self.cfg["VWAPMR_STOP_ATR"] * atr), min_dist)
        else:
            risk = max((extreme + self.cfg["VWAPMR_STOP_ATR"] * atr) - c, min_dist)
        reward = abs(vwap - c)
        if reward < self.cfg["VWAPMR_MIN_RR"] * risk:
            return
        label = "VWAPMR"
        if self.cfg["RANDOM_DIRECTION"]:
            direction = self.coin.flip()
            label = "VWAPMR RANDOM"
        if direction > 0:
            stop = round_to_tick(c - risk, self.tick, "down")
            target = c + reward
        else:
            stop = round_to_tick(c + risk, self.tick, "up")
            target = c - reward
        self.submit_entry(direction, None, stop, c, label, target=target)

    def scalp_entry(self):
        if not self.in_entry_window():
            return
        if self.last_exit_time is not None:
            if (self.now - self.last_exit_time).total_seconds() < 60 * self.cfg["SCALP_COOLDOWN_MIN"]:
                return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        d = self.data
        atr = self.atr[0]
        if atr <= 0:
            return
        o, h, lo, c = d.open[0], d.high[0], d.low[0], d.close[0]
        fast, slow = self.ema_fast[0], self.ema_slow[0]
        direction = 0
        if fast > slow and lo <= fast and c > fast and c > o:
            direction = 1
        elif fast < slow and h >= fast and c < fast and c < o:
            direction = -1
        if direction == 0:
            return
        min_dist = c * self.cfg["SCALP_MIN_STOP_PCT"] / 100.0
        if direction > 0:
            dist = max(c - (lo - self.cfg["SCALP_STOP_ATR"] * atr), min_dist)
        else:
            dist = max((h + self.cfg["SCALP_STOP_ATR"] * atr) - c, min_dist)
        label = "SCALP"
        if self.cfg["RANDOM_DIRECTION"]:
            direction = self.coin.flip()      # same moment and distances, random side
            label = "SCALP RANDOM"
        if direction > 0:
            stop = round_to_tick(c - dist, self.tick, "down")
        else:
            stop = round_to_tick(c + dist, self.tick, "up")
        self.submit_entry(direction, None, stop, c, label)

    def orb_update_bar(self):
        d = self.data
        self.daily_atr.update(self.guard.day, d.high[0], d.low[0], d.close[0])
        n_bars = int(self.cfg["ORB_MINUTES"]) // self.bar_minutes
        if n_bars < 1 or self.clock().weekday() >= 5:
            return
        if self.minutes_now() != self.session_start + int(self.cfg["ORB_MINUTES"]):
            return
        hi = max([d.high[-i] for i in range(n_bars)])
        lo = min([d.low[-i] for i in range(n_bars)])
        op = d.open[-(n_bars - 1)]
        cl = d.close[0]
        rng = hi - lo
        info = {"high": hi, "low": lo, "open": op, "close": cl, "range": rng,
                "day": self.guard.day, "valid": True, "why": "ok"}
        history = self.orb_ranges[-int(self.cfg["ORB_RANGE_LOOKBACK"]):]
        if rng <= 0 or abs(cl - op) < self.cfg["ORB_DOJI_BODY_PCT"] / 100.0 * rng:
            info["valid"], info["why"] = False, "doji"
        elif len(history) < int(self.cfg["ORB_RANGE_LOOKBACK"]):
            info["valid"], info["why"] = False, "not enough range history"
        else:
            lo_p = percentile(history, self.cfg["ORB_RANGE_MIN_PCTL"])
            hi_p = percentile(history, self.cfg["ORB_RANGE_MAX_PCTL"])
            if rng < lo_p or rng > hi_p:
                info["valid"], info["why"] = False, "range {:.1f} outside [{:.1f}, {:.1f}]".format(rng, lo_p, hi_p)
        if info["valid"] and self.cfg["ORB_VOL_FILTER"]:
            ok, now, thr = self.daily_atr.vol_ok(self.cfg["ORB_VOL_LOOKBACK_DAYS"],
                                                 self.cfg["ORB_VOL_MIN_HISTORY"],
                                                 self.cfg["ORB_VOL_FALLBACK_ATR_PCT"])
            if ok:
                info["why"] = "ok (ATR {:.2f}% >= {:.2f}%)".format(now, thr)
            else:
                info["valid"] = False
                if now is None:
                    info["why"] = "quiet market filter: daily ATR not ready"
                else:
                    info["why"] = "quiet market: ATR {:.2f}% < {:.2f}%".format(now, thr)
        if info["valid"]:
            info["direction"] = 1 if cl > op else -1
            if self.cfg["RANDOM_DIRECTION"]:
                info["direction"] = self.coin.flip()
        self.orb_ranges.append(rng)
        self.orb_today = info
        self.log("ORB range H={:.2f} L={:.2f} size={:.2f} -> {}".format(hi, lo, rng, info["why"]))

    def orb_entry(self):
        info = self.orb_today
        if info is None or not info["valid"] or info["day"] != self.guard.day:
            return
        if self.orb_done_day == self.guard.day or not self.in_entry_window():
            return
        ok, why = self.guard.can_open(self.now, 0)
        if not ok:
            return
        self.orb_done_day = self.guard.day          # one attempt per day
        off = int(self.cfg["ORB_ENTRY_OFFSET_TICKS"]) * self.tick
        direction = info["direction"]
        if direction > 0:
            entry = round_to_tick(info["high"] + off, self.tick, "up")
        else:
            entry = round_to_tick(info["low"] - off, self.tick, "down")
        if self.cfg["ORB_STOP_MODE"] == "atr":
            atr = self.daily_atr.value()
            if atr is None:
                self.log("ORB skip: daily ATR not ready")
                return
            dist = self.cfg["ORB_STOP_ATR_FRAC"] * atr
            stop = entry - dist if direction > 0 else entry + dist
        else:
            stop = info["low"] if direction > 0 else info["high"]
        stop = round_to_tick(stop, self.tick, "down" if direction > 0 else "up")
        c = self.data.close[0]
        # the breakout level must still be on the right side of the price
        if (direction > 0 and entry <= c) or (direction < 0 and entry >= c):
            self.log("ORB skip: price already beyond the entry level")
            return
        self.submit_entry(direction, entry, stop, entry, "ORB" + (" RANDOM" if self.cfg["RANDOM_DIRECTION"] else ""))

    def submit_entry(self, direction, entry_price, stop, planned_entry, label, target=None):
        # Entry + hard stop as one bracket. entry_price None = market order.
        equity = self.broker.getvalue()
        lots, why = self.guard.size_position(planned_entry, stop, equity)
        if lots <= 0:
            self.log("SKIP " + label + ": " + why)
            return
        kw = {"data": self.exec_data, "size": lots, "stopprice": stop, "limitexec": None}
        if entry_price is None:
            kw["exectype"] = bt.Order.Market
        else:
            kw["exectype"] = bt.Order.Stop
            kw["price"] = entry_price
        if direction > 0:
            orders = self.buy_bracket(**kw)
        else:
            orders = self.sell_bracket(**kw)
        self.entry_order = orders[0]
        self.stop_order = orders[1]
        self.trade_info = {"direction": direction, "lots": lots, "stop": stop, "initial_stop": stop,
                           "planned": planned_entry,
                           "label": label, "filled": False, "bars": 0, "exit_reason": None,
                           "fill_price": None, "fill_time": None, "target_placed": False,
                           "target_price": target,
                           "margin_pct": self.guard.margin_used(lots, planned_entry) / equity * 100.0}
        self.log("ORDER {} {} {} lots, entry {}, stop {} ({})".format(
            label, "BUY" if direction > 0 else "SELL", lots,
            "market" if entry_price is None else entry_price, stop, why))

    def manage_pending_entry(self):
        # ORB stop-entry orders: cancel when the window closes or the guard says no.
        ok, why = self.guard.can_open(self.now, 0)
        m = self.minutes_now()
        if not ok or m > self.last_entry or self.session_exit_due():
            self.log("CANCEL pending entry: " + (why if not ok else "entry window over"))
            self.cancel(self.entry_order)

    # ------------------------------------------------------------ exits
    def manage_position(self, guard_reason):
        t = self.trade_info
        t["bars"] += 1
        reason = guard_reason
        if reason is None:
            reason = self.exit_signal(t)
        if reason is None:
            if self.mode == "NOISE":
                self.noise_trail(t)
            self.maybe_place_target(t)
            return
        forced = reason in PropRiskGuard.FORCED_REASONS
        ok, why = self.guard.exit_allowed(self.now, forced)
        if not ok:
            if self.deferred_logged != why:
                self.log("EXIT " + reason + " deferred: " + why)
                self.deferred_logged = why
            return
        self.exit_position(reason)

    def exit_signal(self, t):
        if self.session_exit_due():
            return "SESSION_END"
        if self.mode in ("SCALP", "VWAPMR"):
            hold = self.cfg["SCALP_MAX_HOLD_MIN"] if self.mode == "SCALP" else self.cfg["VWAPMR_MAX_HOLD_MIN"]
            if t["filled"] and self.guard.held_seconds(self.now) >= 60 * hold:
                return "TIME_STOP"
            return None
        if self.mode == "NOISE":
            # the paper's exit: at a check time, close back inside max(upper band, VWAP)
            if t["filled"] and self.noise_check_time() and self.noise_trailing():
                level = self.noise_trail_level(t["direction"])
                c = self.data.close[0]
                if level is not None and ((t["direction"] > 0 and c < level) or (t["direction"] < 0 and c > level)):
                    return "NOISE_EXIT"
            return None
        if self.mode != "RSI2":
            return None
        c = self.data.close[0]
        if t["direction"] > 0:
            if c > self.ema_exit[0]:
                return "EMA_EXIT"
            if self.rsi[0] > self.cfg["RSI_LONG_EXIT"]:
                return "RSI_EXIT"
        else:
            if c < self.ema_exit[0]:
                return "EMA_EXIT"
            if self.rsi[0] < self.cfg["RSI_SHORT_EXIT"]:
                return "RSI_EXIT"
        if t["bars"] >= int(self.cfg["TIME_STOP_BARS"]):
            return "TIME_STOP"
        return None

    def maybe_place_target(self, t):
        # Profit target (ORB R target or SR level): placed only after the
        # minimum hold time, so a fast profit can never be closed inside 2 minutes.
        if t["target_placed"] or not t["filled"]:
            return
        r = self.cfg["SCALP_TARGET_R"] if self.mode == "SCALP" else self.cfg["ORB_TARGET_R"]
        if t.get("target_price") is None and (self.mode not in ("ORB", "SCALP") or r <= 0):
            return
        ok, why = self.guard.exit_allowed(self.now, False)
        if not ok:
            return
        risk_pts = abs(t["fill_price"] - t["stop"])
        if t["direction"] > 0:
            if t.get("target_price") is not None:
                price = round_to_tick(t["target_price"], self.tick, "down")
            else:
                price = round_to_tick(t["fill_price"] + r * risk_pts, self.tick, "down")
            if price <= self.data.close[0]:
                self.exit_position("TARGET_PASSED")
                return
            self.target_order = self.sell(data=self.exec_data, size=t["lots"], exectype=bt.Order.Limit,
                                          price=price, oco=self.stop_order)
        else:
            if t.get("target_price") is not None:
                price = round_to_tick(t["target_price"], self.tick, "up")
            else:
                price = round_to_tick(t["fill_price"] - r * risk_pts, self.tick, "up")
            if price >= self.data.close[0]:
                self.exit_position("TARGET_PASSED")
                return
            self.target_order = self.buy(data=self.exec_data, size=t["lots"], exectype=bt.Order.Limit,
                                         price=price, oco=self.stop_order)
        t["target_placed"] = True
        self.log("TARGET placed at " + str(price))

    def exit_position(self, reason):
        t = self.trade_info
        t["exit_reason"] = reason
        for o in (self.target_order, self.stop_order):
            if o is not None and o.alive():
                self.cancel(o)
        self.close_order = self.close(data=self.exec_data)

    # ------------------------------------------------------------ broker events
    def same_order(self, a, b):
        # Backtrader passes a COPY of the order to notify_order, so compare refs.
        return a is not None and b is not None and a.ref == b.ref

    def notify_order(self, order):
        if order.status in (order.Submitted, order.Accepted):
            return
        self.ny_now = self.guard.ny(self.exec_bar_end())
        t = self.trade_info
        if self.same_order(order, self.entry_order):
            if order.status == order.Completed:
                fill_time = self.exec_bar_end() - dtm.timedelta(minutes=self.exec_minutes)
                t["filled"] = True
                t["fill_price"] = order.executed.price
                t["fill_time"] = fill_time
                self.guard.register_entry(fill_time, t["direction"], t["lots"], order.executed.price, t["stop"])
                self.log("ENTRY {} {} {} lots @ {:.2f} stop {:.2f} risk ${:.2f} margin {:.1f}% | {}".format(
                    t["label"], "LONG" if t["direction"] > 0 else "SHORT", t["lots"], order.executed.price,
                    t["stop"], self.guard.open_trade["risk"], t["margin_pct"], self.guard.state_str()))
            else:
                self.log("Entry order " + order.getstatusname() + " (no trade)")
                self.entry_order = None
                self.stop_order = None
                self.trade_info = None
            return
        if self.same_order(order, self.stop_order) and order.status == order.Completed:
            if t is not None and t["exit_reason"] is None:
                t["exit_reason"] = "STOP"
        elif self.same_order(order, self.target_order) and order.status == order.Completed:
            if t is not None and t["exit_reason"] is None:
                t["exit_reason"] = "TARGET"
        elif self.same_order(order, self.close_order) and order.status != order.Completed:
            self.log("!!! close order " + order.getstatusname() + ", will retry")
            self.close_order = None
        if order.status in (order.Margin, order.Rejected):
            self.log("!!! order " + order.getstatusname())

    def notify_trade(self, trade):
        if not trade.isclosed:
            return
        self.now = self.exec_bar_end()
        self.ny_now = self.guard.ny(self.now)
        pnl = trade.pnlcomm
        self.balance += pnl
        t = self.trade_info or {}
        r = self.guard.register_exit(self.now, pnl)
        exit_time = self.exec_bar_end()
        held_min = None
        if t.get("fill_time") is not None:
            held_min = (exit_time - t["fill_time"]).total_seconds() / 60.0
        rec = {
            "entry_time_ny": self.guard.ny(t["fill_time"]) if t.get("fill_time") else None,
            "fill_time": t.get("fill_time"),        # bar-open time of the fill, data clock
            "exit_time_ny": self.guard.ny(exit_time),
            "day": self.guard.day,
            "direction": t.get("direction"),
            "lots": t.get("lots"),
            "entry": t.get("fill_price"),
            "stop": t.get("stop"),                  # last stop (may have trailed)
            "initial_stop": t.get("initial_stop"),
            "pnl": pnl,
            "r": r,
            "reason": t.get("exit_reason") or "UNKNOWN",
            "held_min": held_min,
            "label": t.get("label"),
        }
        self.trade_records.append(rec)
        self.last_exit_time = exit_time
        self.log("EXIT {} {} pnl ${:+.2f} R={} held {} min | dayPnL ${:+.2f} | {}".format(
            rec["reason"], t.get("label"), pnl, "n/a" if r is None else "{:+.2f}".format(r),
            "?" if held_min is None else "{:.0f}".format(held_min),
            self.guard.day_pnl(self.broker.getvalue()), self.guard.state_str(self.broker.getvalue())))
        # clean up any order left over from this trade
        for o in (self.target_order, self.stop_order):
            if o is not None and o.alive():
                self.cancel(o)
        self.entry_order = None
        self.stop_order = None
        self.target_order = None
        self.close_order = None
        self.trade_info = None
        self.deferred_logged = None

    # ------------------------------------------------------------ end of test
    def stop(self):
        n = len(self.trade_records)
        wins = len([x for x in self.trade_records if x["pnl"] > 0])
        rs = [x["r"] for x in self.trade_records if x["r"] is not None]
        self.log("SUMMARY strategy={} trades={} wins={} totalR={:+.2f} final equity {:.2f} | {}".format(
            self.mode, n, wins, sum(rs), self.broker.getvalue(), self.guard.state_str()))
        self.log("SUMMARY worst day {:.2f}% | firm breach: {}".format(
            self.guard.worst_day_pct, self.guard.firm_breach or "none"))


# ===== END OF FILE: if this line is missing in Studio, the copy was cut off =====
