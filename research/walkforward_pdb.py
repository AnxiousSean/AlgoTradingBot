"""Walk-forward for PDB: train 2 years -> test next 6 months, rolling. Grid chosen on train by R/maxDD."""
import os, sys, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intraday as I, breakout as B
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
GRID = list(itertools.product([0, 1, 2], [0.75, 1.0, 1.5], ["ema20", "ema50"]))
Ms = {s: I.build(I.load(f"{ROOT}/data/crypto/{s}_5m.parquet")) for s in SYMS}
T = {g: pd.concat([B.run(Ms[s], (12, 0), g[1], g[2], g[0], "trade")[0].assign(sym=s) for s in SYMS]) for g in GRID}
def rdd(t):
    if len(t) == 0: return -np.inf
    e = t.sort_values("exit_day").R.cumsum(); dd = (e.cummax() - e).max()
    return e.iloc[-1] / max(dd, 1.0)
rows = []
for ts in pd.date_range("2021-01-01", "2026-07-01", freq="6MS"):
    tr0, te1 = ts - pd.DateOffset(years=2), ts + pd.DateOffset(months=6)
    best = max(GRID, key=lambda g: rdd(T[g][(T[g].day >= tr0) & (T[g].day < ts)]))
    te = T[best][(T[best].day >= ts) & (T[best].day < te1)].sort_values("exit_day")
    e = te.R.cumsum(); dd = (e.cummax() - e).max() if len(e) else 0
    fixed = T[(1, 1.0, "ema20")]; fx = fixed[(fixed.day >= ts) & (fixed.day < te1)]
    rows.append(dict(test=f"{ts.date()}..{(te1 - pd.Timedelta(days=1)).date()}", chosen=f"hold{best[0]} stop{best[1]} {best[2]}",
                     n=len(te), wr=round((te.R > 0).mean(), 2), R=round(te.R.sum(), 1), maxddR=round(dd, 1),
                     pct_at_025=round(te.R.sum() * 0.25, 1), pct_at_05=round(te.R.sum() * 0.5, 1),
                     fixed_R=round(fx.R.sum(), 1)))
df = pd.DataFrame(rows); df.to_csv(f"{ROOT}/reports/pdb_walkforward.csv", index=False)
pd.set_option("display.width", 200); print(df.to_string(index=False))
print("windows negative:", (df.R < 0).sum(), "of", len(df), "| worst window R", df.R.min(), "| total R", df.R.sum().round(1),
      "| fixed-params total R", df.fixed_R.sum().round(1), "worst fixed", df.fixed_R.min())
