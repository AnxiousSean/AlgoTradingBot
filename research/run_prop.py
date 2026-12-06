import os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intraday as I, breakout as B, prop_sim as PS
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
CFG = dict(end_ny=(12, 0), stop_atr=1.0, ema="ema20", hold_days=1, weekend=os.environ.get("WEEKEND", "trade"))
OOS = pd.Timestamp("2024-01-01")
RISKS = [0.25, 0.5, 0.75, 1.0]


def build_table():
    T, Rr, days, P = {}, {}, None, {}
    for s in SYMS:
        M = I.build(I.load(f"{ROOT}/data/crypto/{s}_5m.parquet"))
        T[s], Rr[s] = B.run(M, **CFG)
        P[s] = (M["days"], B.run.path)
        T[s]["sym"] = s
        days = M["days"] if days is None else days.union(M["days"])
    return PS.daily_table(T, Rr, days, P), pd.concat(T.values())


if __name__ == "__main__":
    tab, trades = build_table()
    tab = tab[tab.index >= "2019-02-01"]
    out = dict(cfg=CFG, mc={}, replay={})
    rng = np.random.default_rng(7)
    for period, sub in (("oos", tab[tab.index >= OOS]), ("full", tab)):
        dE, lo, dB = PS.block_bootstrap(sub, 10000, 730, rng)
        for mode in ("guards", "guards_no_dd_halt", "no_guards"):
            for r in RISKS:
                o = PS.simulate_paths(dE, lo, dB, r, 8.0, guard=(mode != "no_guards"), dd_halt=(mode == "guards"))
                out["mc"][f"{period}|{mode}|risk={r}"] = PS.summarize(o)
    # historical replay: start a challenge every 7 days in the OOS period
    v = tab[["dE", "low", "dBal"]].to_numpy()
    starts = [i for i, d in enumerate(tab.index) if d >= OOS][::7]
    for r in RISKS:
        P = len(starts); H = len(tab)
        dE = np.zeros((P, H)); lo = np.zeros((P, H)); dB = np.zeros((P, H))
        for k, s0 in enumerate(starts):
            n = H - s0; dE[k, :n], lo[k, :n], dB[k, :n] = v[s0:, 0], v[s0:, 1], v[s0:, 2]
        for mode in ("guards", "guards_no_dd_halt"):
            k = f"{mode}|risk={r}"
            out["replay"][k] = PS.summarize(PS.simulate_paths(dE, lo, dB, r, 8.0, guard=True, dd_halt=(mode == "guards")))
            out["replay"][k]["starts"] = P
    tab.to_csv(f"{ROOT}/reports/pdb_daily_R.csv")
    trades.to_csv(f"{ROOT}/reports/pdb_trades.csv", index=False)
    json.dump(out, open(f"{ROOT}/reports/pdb_prop_{CFG['weekend']}.json", "w"), indent=1, default=float)
    pd.set_option("display.width", 220)
    print(pd.DataFrame(out["mc"]).T.round(3).to_string())
    print("\nREPLAY (OOS starts every 7 days, guard on)")
    print(pd.DataFrame(out["replay"]).T.round(3).to_string())
    print("\nworst portfolio day (R):", tab["low"].min().round(2), " days with low <= -4R:", (tab["low"] <= -4).sum())
