"""Compare HistData bars/indicators with what TradeLocker Studio printed in the Phase 0 probe.
Same instrument, timeframe, start date and indicator settings; Studio starts with no warm-up."""
import datetime as dt
import os
import sys

import backtrader as bt
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import bt_harness as H  # noqa: E402
from fx import costs as K  # noqa: E402
from fx.base import BaseFXStrategy  # noqa: E402

# values copied from probe_logs/ (Studio, GFT feed, bid)
STUDIO = {
    ("EURUSD", "H1"): dict(start=dt.datetime(2024, 1, 1), first=(1.10445, 1.10452, 1.10411, 1.10437),
                           at=dt.datetime(2024, 1, 16, 17), ind=dict(EMA20=1.08995, EMA50=1.09239, EMA200=1.09435,
                           ATR14=0.00161, ADX14=49.19337, RSI14=27.51379, BBtop=1.09565, Highest55=1.09864),
                           bars=3099),
    ("USDJPY", "H1"): dict(start=dt.datetime(2024, 1, 1), first=(140.861, 140.954, 140.831, 140.885),
                           at=dt.datetime(2024, 1, 16, 17), ind=dict(EMA20=146.44725, EMA50=145.97410, EMA200=144.83024,
                           ATR14=0.25505, ADX14=35.55070, RSI14=83.39504, BBtop=147.26880, Highest55=147.26700),
                           bars=3096),
    ("EURGBP", "M15"): dict(start=dt.datetime(2024, 3, 1), first=(0.85573, 0.85594, 0.85571, 0.85590),
                            at=dt.datetime(2024, 3, 5, 16, 45), ind=dict(EMA20=0.85454, EMA50=0.85494, EMA200=0.85558,
                            ATR14=0.00037, ADX14=36.57634, RSI14=45.22115, BBtop=0.85583, Highest55=0.85601),
                            bars=4031),
}


class Ind(BaseFXStrategy):
    params = (("at", None),)

    def __init__(self):
        super().__init__()
        d = self.data
        self.i = dict(EMA20=bt.ind.EMA(d.close, period=20), EMA50=bt.ind.EMA(d.close, period=50),
                      EMA200=bt.ind.EMA(d.close, period=200), ATR14=bt.ind.ATR(d, period=14),
                      ADX14=bt.ind.ADX(d, period=14), RSI14=bt.ind.RSI(d.close, period=14),
                      BB=bt.ind.BollingerBands(d.close, period=20, devfactor=2.2),
                      Highest55=bt.ind.Highest(d.high, period=55))
        self.got, self.first, self.n = None, None, 0

    def prenext(self):
        self._obs()

    def next(self):
        self._obs()
        if self.bar_start() == self.p.at:
            self.got = {k: (v.top[0] if k == "BB" else v[0]) for k, v in self.i.items()}

    def _obs(self):
        self.n += 1
        if self.first is None:
            d = self.data
            self.first = (self.bar_start(), d.open[0], d.high[0], d.low[0], d.close[0])


def main():
    for (pair, tf), s in STUDIO.items():
        end = s["start"] + (dt.timedelta(days=181) if tf == "H1" else dt.timedelta(days=60))
        r = H.run(Ind, pair, tf, s["start"], end, params=dict(at=s["at"]), costs=K.ZERO, warmup_days=0)
        st = r["strategy"]
        print("== %s %s  bars local=%d studio=%d" % (pair, tf, st.n, s["bars"]))
        print("   first bar local %s O=%.5f H=%.5f L=%.5f C=%.5f" % st.first)
        print("   first bar studio                     O=%.5f H=%.5f L=%.5f C=%.5f" % s["first"])
        got = st.got or {}
        if not got:
            print("   (HistData has no bar at %s -> indicator comparison skipped for this pair)" % s["at"])
            continue
        for k, v in s["ind"].items():
            g = got.get("BB" if k == "BBtop" else k)
            if g is None:
                print("   %-9s studio=%.5f local=n/a" % (k, v))
                continue
            print("   %-9s studio=%-11.5f local=%-11.5f diff=%+.2f%%" % (k, v, g, 100 * (g - v) / v))


if __name__ == "__main__":
    main()
