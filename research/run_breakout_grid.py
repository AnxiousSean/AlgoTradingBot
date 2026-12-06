import os, sys, itertools, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intraday as I, breakout as B
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
OOS = pd.Timestamp("2024-01-01")
Ms = {}
for s in SYMS:
    Ms[s] = I.build(I.load(f"{ROOT}/data/crypto/{s}_5m.parquet")); Ms[s]["sym"] = s
    dd = Ms[s]["days"]; print(s, "missing days:", (pd.Series(dd).diff().dt.days > 1).sum())
rows = []
for hold, satr, ema, wk in itertools.product([0, 1, 2], [0.75, 1.0, 1.5], ["ema20", "ema50"], ["trade", "flat"]):
    t = pd.concat([B.run(Ms[s], (12, 0), satr, ema, hold, wk)[0] for s in SYMS])
    r = dict(hold=hold, stop_atr=satr, ema=ema, weekend=wk)
    for tag, x in (("is", t[t.day < OOS]), ("oos", t[t.day >= OOS])):
        st = I.stats(x)
        R = x.R.sum(); r.update({f"{tag}_n": st["n"], f"{tag}_wr": st["wr"], f"{tag}_pf": st["pf"],
                                 f"{tag}_avgR": st["avgR"], f"{tag}_totR": R, f"{tag}_ddR": st["maxddR"],
                                 f"{tag}_R/dd": R / st["maxddR"]})
    rows.append(r)
res = pd.DataFrame(rows)
res.to_csv(f"{ROOT}/reports/breakout_hold_grid.csv", index=False)
pd.set_option("display.width", 250)
print(res.sort_values("is_R/dd", ascending=False).round(2).to_string(index=False))
