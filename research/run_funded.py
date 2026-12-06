"""Funded-account view: 12 months, no target. GFT funded rules + PropGuard.
Outputs P(breach), P(PropGuard halt), 12-month return distribution, payout-day counts."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prop_sim as PS
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
d = pd.read_csv(f"{ROOT}/reports/pdb_daily_R.csv", index_col=0, parse_dates=True)
oos = d[d.index >= "2024-01-01"]
rng = np.random.default_rng(11)
dE, lo, dB = PS.block_bootstrap(oos, 10000, 365, rng)
rows = {}
MODES = {"halt -6%": dict(dd_halt=True), "scaling 2/4%": dict(dd_halt=False),
         "scaling 2/4/6% (deployed)": dict(dd_halt=False, deep_step=True)}
for r in (0.25, 0.3, 0.35, 0.4, 0.45):
    for name, kw in MODES.items():
        o = PS.simulate_paths(dE, lo, dB, r, 0, guard=True, phases=(1e9,), **kw)
        ret = o["final_eq"] / PS.START - 1
        alive = o["status"] == 0
        rows[f"{r}% {name}"] = dict(
            p_breach=(o["status"] == 2).mean(), p_halted=(o["status"] == 3).mean(),
            ret_median=np.median(ret), ret_p10=np.percentile(ret, 10), ret_p90=np.percentile(ret, 90),
            p_year_loss=(ret < 0).mean(), goat_guard_max_open_loss=4 * 1.04 * r / 100)
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).T.round(3).to_string())
