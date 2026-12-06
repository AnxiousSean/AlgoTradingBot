"""Parity: Backtrader bot (guards off) vs research/breakout.py, same data and rules."""
import sys, os
import numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "research")); sys.path.insert(0, os.path.join(ROOT, "tools"))
import intraday as I, breakout as B, run_bot_local as RL

sym = sys.argv[1]
M = I.build(I.load(f"{ROOT}/data/crypto/{sym}_5m.parquet"))
rt, _ = B.run(M, (12, 0), 1.0, "ema20", 1, "trade")
rt["grossR"] = rt.side * (rt.exit - rt.entry) / (rt.entry - rt.stop).abs()
st, cer, secs = RL.run(sym, parity=True, quiet=True)
bt_ = pd.DataFrame(st.trades)
bt_["day"] = pd.to_datetime(bt_["day"])
rt = rt[rt.day >= bt_.day.min()]
def s(R): return dict(n=len(R), wr=round((R > 0).mean(), 3), pf=round(R[R > 0].sum() / -R[R < 0].sum(), 3), avgR=round(R.mean(), 3))
print(f"{sym} ({secs:.0f}s)  research: {s(rt.grossR)}  bot: {s(bt_.R)}")
m = rt.merge(bt_, on="day", suffixes=("_r", "_b"))
print(f"  same entry day: {len(m)} of research {len(rt)} / bot {len(bt_)}; "
      f"same side {(m.side_r == m.side_b).mean():.3f}; same exit type {((m.how_r == 'stop') == (m.how_b == 'stop')).mean():.3f}; "
      f"median |entry diff| {(m.entry_r - m.entry_b).abs().div(m.entry_r).median()*1e4:.2f} bp")
