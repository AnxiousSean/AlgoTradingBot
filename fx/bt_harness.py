"""Local Backtrader harness that behaves like TradeLocker Studio, plus realistic costs.

Matches Studio (PLATFORM_NOTES.md):
  * size is in LOTS (1 lot = 100,000 units), P&L and margin in USD (quote -> USD conversion),
    leverage 1:50, margin = notional / 50; equity = broker.getvalue();
  * bars are stamped like Studio: bar END minus 1 ms, UTC, naive datetimes;
  * one data feed per run; market orders fill at the next bar's open; Market/Limit/Stop only.
Adds what Studio leaves out: bid/ask spread by hour, commission, slippage, swap, gap fills.
"""
import datetime as dt
import os
import sys

import backtrader as bt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import config as C  # noqa: E402
from fx import costs as K  # noqa: E402
from fx import timeutil as T  # noqa: E402

TF_MINUTES = {"M1": 1, "M15": 15, "H1": 60, "H4": 240}
_cache = {}


def load_bars(pair, tf):
    key = (pair, tf)
    if key not in _cache:
        _cache[key] = pd.read_parquet(os.path.join(C.BARS, "%s_%s.parquet" % (pair, tf)))
    return _cache[key]


class Conversion:
    """quote-currency -> USD factor at a given UTC time (uses H1 closes of the conversion pair)."""

    def __init__(self, pair):
        spec = C.QUOTE_TO_USD[pair]
        self.const = None
        if spec is None:
            self.const = 1.0
            return
        src, invert = spec
        s = load_bars(src, "H1")["close"]
        self.t = s.index.values.astype("datetime64[ns]").astype(np.int64)
        v = s.values
        self.v = 1.0 / v if invert else v

    def at(self, when):
        if self.const is not None:
            return self.const
        # H1 bars are indexed by OPEN time; a close is only known one hour later (no look-ahead)
        t = np.datetime64(when - dt.timedelta(hours=1), "ns").astype(np.int64)
        i = np.searchsorted(self.t, t, side="right") - 1
        return float(self.v[max(i, 0)])


class FXCommInfo(bt.CommInfoBase):
    """Lots, USD P&L, 1:50 margin, commission + slippage per lot per side."""
    params = (("stocklike", False), ("commtype", bt.CommInfoBase.COMM_FIXED), ("percabs", True),
              ("pair", "EURUSD"), ("costs", None), ("conv", None), ("clock", None))

    def _f(self):
        return self.p.conv.at(self.p.clock())

    def get_margin(self, price):
        return price * C.contract(self.p.pair) * self._f() / C.LEVERAGE

    def profitandloss(self, size, price, newprice):
        return size * (newprice - price) * C.contract(self.p.pair) * self._f()

    def cashadjust(self, size, price, newprice):
        return self.profitandloss(size, price, newprice)

    def _getcommission(self, size, price, pseudoexec):
        k = self.p.costs
        slip_usd = k.slippage_pips * C.PIP[self.p.pair] * C.contract(self.p.pair) * self._f()
        return abs(size) * (k.commission + slip_usd)


class FXBroker(bt.brokers.BackBroker):
    """BackBroker on BID candles: buys execute/trigger on the ASK (bid + hourly spread);
    swap charged at every 17:00 New York rollover a position is held through."""
    params = (("pair", "EURUSD"), ("costs", None), ("tfmin", 60))

    def __init__(self):
        super().__init__()
        self.swap_paid = 0.0
        self.swap_open = 0.0          # swap accrued by the current position (attributed to its trade)
        self.same_bar_exits = 0
        self._prev_start = None

    def _bar_start(self, data):
        return T.bar_start_from_stamp(data.datetime.datetime(0), self.p.tfmin)

    def _try_exec(self, order):
        data = order.data
        sh = 0.0
        if order.isbuy():
            sh = K.spread_pips(self.p.pair, self._bar_start(data), self.p.costs.spread_scale) * C.PIP[self.p.pair]
        popen, phigh, plow, pclose = data.open[0] + sh, data.high[0] + sh, data.low[0] + sh, data.close[0] + sh
        pcreated = order.created.price
        if order.exectype == bt.Order.Market:
            self._try_exec_market(order, popen, phigh, plow)
        elif order.exectype == bt.Order.Close:
            self._try_exec_close(order, pclose)
        elif order.exectype == bt.Order.Limit:
            self._try_exec_limit(order, popen, phigh, plow, pcreated)
        elif order.exectype == bt.Order.Stop:
            self._try_exec_stop(order, popen, phigh, plow, pcreated, pclose)
        else:
            order.reject(self)   # Studio supports Market/Limit/Stop only
            self.notify(order)

    def next(self):
        # swap: one charge per 17:00 NY reset crossed between the previous bar start and this one
        d = getattr(self, "feed", None)
        if self.p.costs.swap and d is not None:
            if len(d):
                start = self._bar_start(d)
                if self._prev_start is not None:
                    r = T.last_reset_utc(start)
                    if self._prev_start < r <= start:
                        pos = self.getposition(d)
                        if pos.size:
                            ny = T.utc_to_ny(r)
                            mult = 3 if ny.weekday() == 2 else 1      # Wednesday rollover x3
                            fee = abs(pos.size) * K.SWAP_USD_PER_LOT_NIGHT[self.p.pair] * mult
                            self.add_cash(-fee)
                            self.swap_paid += fee
                            self.swap_open += fee
                self._prev_start = start
        super().next()
        self._same_bar_children()

    def _same_bar_children(self):
        """Stock Backtrader activates bracket legs one bar AFTER the entry fills, so a stop hit
        inside the entry bar is ignored (optimistic). Activate and test them on the entry bar,
        stop before target (if both are touched we assume the stop came first)."""
        acts = []
        while self._toactivate:
            acts.append(self._toactivate.popleft())
        if not acts:
            return
        for o in acts:
            o.activate()
        for o in sorted(acts, key=lambda o: 0 if o.exectype == bt.Order.Stop else 1):
            if not o.alive():
                continue
            try:
                self.pending.remove(o)          # BackBroker.next() pops an order before trying it
            except ValueError:
                continue
            self._try_exec(o)
            if o.alive():
                self.pending.append(o)
            elif o.status == bt.Order.Completed:
                self.same_bar_exits += 1
                self._bracketize(o)
        self._get_value()


def make_feed(pair, tf, start, end, warmup_days=60):
    """Studio-like feed: bar END - 1 ms stamps. Includes `warmup_days` before `start` for indicators
    (the strategy must not trade before `start`, see BaseFXStrategy.trading_allowed)."""
    df = load_bars(pair, tf)
    lo = pd.Timestamp(start) - pd.Timedelta(days=warmup_days)
    df = df[(df.index >= lo) & (df.index < pd.Timestamp(end))].copy()
    df.index = df.index + pd.Timedelta(minutes=TF_MINUTES[tf]) - pd.Timedelta(milliseconds=1)
    df["volume"] = df.get("n_m1", 0)
    feed = bt.feeds.PandasData(dataname=df[["open", "high", "low", "close", "volume"]],
                               timeframe=bt.TimeFrame.Minutes, compression=TF_MINUTES[tf], name=pair)
    return feed


class EquityRecorder(bt.Analyzer):
    """Equity at each bar close plus a worst-case intrabar equity (position marked at the bar's
    adverse extreme) -> used for daily lows in the prop-firm simulator."""

    def start(self):
        self.rows = []

    def next(self):
        b = self.strategy.broker
        d = self.strategy.datas[0]
        v = b.getvalue()
        pos = b.getposition(d)
        low = v
        if pos.size:
            ci = b.getcommissioninfo(d)
            adverse = d.low[0] if pos.size > 0 else d.high[0]
            low = v + ci.profitandloss(pos.size, d.close[0], adverse)
        self.rows.append((d.datetime.datetime(0), v, low, b.getcash()))

    def get_analysis(self):
        return pd.DataFrame(self.rows, columns=["dt", "equity", "equity_low", "cash"]).set_index("dt")


class TradeRecorder(bt.Analyzer):
    """Closed trades with entry/exit time and price, lots, net USD P&L and R (if the strategy
    stores the initial risk in USD in self.strategy.trade_risk[trade.ref])."""

    def start(self):
        self.rows = []

    def notify_trade(self, trade):
        if not trade.isclosed:
            return
        s = self.strategy
        risk = getattr(s, "trade_risk", {}).get(trade.ref)
        swap = s.broker.swap_open
        s.broker.swap_open = 0.0
        meta = getattr(s, "trade_meta", {}).get(trade.ref, {})
        h0 = trade.history[0] if trade.history else None
        size = abs(h0.event.size) if h0 is not None else float("nan")
        self.rows.append(dict(
            ref=trade.ref, pair=s.p.pair if hasattr(s.p, "pair") else "",
            entry_dt=bt.num2date(trade.dtopen), exit_dt=bt.num2date(trade.dtclose),
            direction=meta.get("dir", 0), lots=size, entry=trade.price,
            pnl_gross=trade.pnl, pnl_net=trade.pnlcomm - swap, commission=trade.commission, swap=swap,
            risk_usd=risk, R=((trade.pnlcomm - swap) / risk) if risk else float("nan"),
            bars=trade.barlen, **{"m_" + k: v for k, v in meta.items() if k != "dir"}))

    def get_analysis(self):
        return pd.DataFrame(self.rows)


def run(strategy, pair, tf, start, end, params=None, costs=None, cash=25_000.0, warmup_days=60):
    """Run one strategy on one pair/timeframe. Returns dict(trades, equity, swap, final)."""
    costs = costs or K.DEFAULT
    cer = bt.Cerebro(stdstats=False, tradehistory=True)
    feed = make_feed(pair, tf, start, end, warmup_days)
    cer.adddata(feed)
    broker = FXBroker(pair=pair, costs=costs, tfmin=TF_MINUTES[tf])
    cer.broker = broker
    broker.feed = feed
    broker.setcash(cash)
    conv = Conversion(pair)
    clock = lambda: T.round_minute(feed.datetime.datetime(0)) if len(feed) else pd.Timestamp(start).to_pydatetime()  # noqa: E731
    broker.addcommissioninfo(FXCommInfo(pair=pair, costs=costs, conv=conv, clock=clock))
    p = dict(params or {})
    p.setdefault("pair", pair)
    p.setdefault("trade_start", pd.Timestamp(start).to_pydatetime())
    p.setdefault("tfmin", TF_MINUTES[tf])
    cer.addstrategy(strategy, **p)
    cer.addanalyzer(EquityRecorder, _name="eq")
    cer.addanalyzer(TradeRecorder, _name="tr")
    strat = cer.run()[0]
    eq = strat.analyzers.eq.get_analysis()
    eq = eq[eq.index >= pd.Timestamp(start)]
    return dict(trades=strat.analyzers.tr.get_analysis(), equity=eq, swap=broker.swap_paid,
                same_bar_exits=broker.same_bar_exits,
                final=broker.getvalue(), strategy=strat, costs=costs)
