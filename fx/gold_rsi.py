"""Test of the user's Studio XAUUSD M1 RSI bot (backtest log 2026-12-07), in-sample 2017-2022 only.

Replica of the rule seen in the Studio log: long only, fixed 0.03 lots, market orders on closed M1 bars;
  flat and RSI(14) < 35  -> buy 0.03
  long and RSI(14) > 65  -> sell 0.03 (close)
no stop, no target, no time filter. RSI is Backtrader's own (same as Studio).

Each calendar year runs on its own $25k account (fixed lots, so results add up).
    python -m fx.gold_rsi replica | grid
"""
import json
import os
import sys
from multiprocessing import Pool

import backtrader as bt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import config as C  # noqa: E402
from fx import costs as K  # noqa: E402
from fx.base import BaseFXStrategy  # noqa: E402

OUT = os.path.join(C.REPORTS, "gold_rsi")
YEARS = list(range(2017, 2023))          # in-sample only; 2023+ stays untouched
GOLD = K.CostConfig(slippage_pips=5.0)   # 25c spread (costs.py), $5/lot/side, 5c slippage per fill
GOLD_SPREAD_ONLY = K.CostConfig(commission=0.0, slippage_pips=0.0, swap=False)
GOLD_ZERO = K.CostConfig(zero=True)
COSTS = {"zero": GOLD_ZERO, "spread_only": GOLD_SPREAD_ONLY, "full": GOLD}
# GFT (user, 2026-12-07): "$5 per round lot" on forex and metals -> read as $5 per lot round trip = $2.50 per side,
# raw variable spreads. Optimistic gold scenarios: raw spread 10/15/20c (x the session multipliers), 2c slippage.
for _c in (10, 15, 20):
    COSTS["gft_%dc" % _c] = K.CostConfig(spread_scale=_c / 25.0, commission=2.5, slippage_pips=2.0)


class StudioRSI(BaseFXStrategy):
    params = (("rsi_period", 14), ("rsi_overbought", 65.0), ("rsi_oversold", 35.0), ("lots", 0.03))

    def __init__(self):
        super().__init__()
        self.rsi = bt.ind.RSI(self.data.close, period=self.p.rsi_period)
        self.order = None

    def notify_order(self, order):
        if order.status in (order.Completed, order.Canceled, order.Margin, order.Rejected):
            self.order = None

    def next(self):
        if self.order is not None or not self.trading_allowed():
            return
        if not self.position:
            if self.rsi[0] < self.p.rsi_oversold:
                self.stage_trade(None, {"dir": 1})
                self.order = self.buy(size=self.p.lots)
        elif self.rsi[0] > self.p.rsi_overbought:
            self.order = self.sell(size=self.p.lots)


def run_year(job):
    from fx import bt_harness as H
    year, cost_name, params = job
    r = H.run(StudioRSI, "XAUUSD", "M1", "%d-01-01" % year, "%d-01-01" % (year + 1), params=params,
              costs=COSTS[cost_name], warmup_days=3)
    tr = r["trades"]
    eq = r["equity"]
    peak = eq.equity.cummax()
    return dict(year=year, cost=cost_name, **params, trades=len(tr),
                net=float(tr.pnl_net.sum()) if len(tr) else 0.0,
                gross=float(tr.pnl_gross.sum()) if len(tr) else 0.0,
                win=float((tr.pnl_net > 0).mean()) if len(tr) else np.nan,
                worst_trade=float(tr.pnl_net.min()) if len(tr) else 0.0,
                best_trade=float(tr.pnl_net.max()) if len(tr) else 0.0,
                max_dd_usd=float((peak - eq.equity_low).max()),
                avg_minutes=float(tr.bars.mean()) if len(tr) else np.nan,
                open_at_end=float(r["strategy"].position.size)), tr


def summarize(rows):
    df = pd.DataFrame(rows)
    keys = [k for k in ("cost", "rsi_period", "rsi_oversold", "rsi_overbought") if k in df]
    g = df.groupby(keys).agg(trades=("trades", "sum"), net=("net", "sum"), gross=("gross", "sum"),
                             pos_years=("net", lambda s: int((s > 0).sum())), worst_dd=("max_dd_usd", "max"))
    g["net_per_trade"] = g.net / g.trades
    return df, g


def cmd_replica():
    jobs = [(y, c, {}) for c in ("zero", "spread_only", "full") for y in YEARS]
    with Pool(4) as p:
        res = p.map(run_year, jobs, chunksize=1)
    rows = [r for r, _ in res]
    df, g = summarize(rows)
    df.to_csv(os.path.join(OUT, "replica_by_year.csv"), index=False)
    allt = pd.concat([t.assign(cost=j[1]) for (j, (_, t)) in zip(jobs, res) if len(t)])
    allt[allt.cost == "full"].to_csv(os.path.join(OUT, "replica_trades_full_costs.csv"), index=False)
    print(df[["year", "cost", "trades", "gross", "net", "win", "worst_trade", "max_dd_usd", "avg_minutes"]].round(2).to_string(index=False))
    print(g.round(2).to_string())


def cmd_grid():
    combos = [dict(rsi_period=n, rsi_oversold=float(lo), rsi_overbought=float(100 - lo))
              for n in (7, 14, 21) for lo in (25, 30, 35, 40)]
    jobs = [(y, c, p) for p in combos for c in ("zero", "full") for y in YEARS]
    with Pool(4) as p:
        res = p.map(run_year, jobs, chunksize=1)
    df, g = summarize([r for r, _ in res])
    df.to_csv(os.path.join(OUT, "grid_by_year.csv"), index=False)
    g.to_csv(os.path.join(OUT, "grid.csv"))
    print(g.round(2).to_string())


def cmd_costs():
    sets = [dict(rsi_period=14, rsi_oversold=35.0, rsi_overbought=65.0),
            dict(rsi_period=14, rsi_oversold=25.0, rsi_overbought=75.0),
            dict(rsi_period=21, rsi_oversold=25.0, rsi_overbought=75.0),
            dict(rsi_period=21, rsi_oversold=30.0, rsi_overbought=70.0)]
    jobs = [(y, c, p) for p in sets for c in ("gft_10c", "gft_15c", "gft_20c") for y in YEARS]
    with Pool(4) as p:
        res = p.map(run_year, jobs, chunksize=1)
    df, g = summarize([r for r, _ in res])
    df.to_csv(os.path.join(OUT, "gft_costs_by_year.csv"), index=False)
    g.to_csv(os.path.join(OUT, "gft_costs.csv"))
    print(g.round(2).to_string())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    {"replica": cmd_replica, "grid": cmd_grid, "costs": cmd_costs}[sys.argv[1]]()
