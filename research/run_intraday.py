"""Grid-search intraday families on IN-SAMPLE only, then report OUT-OF-SAMPLE.

IS  = GFT days 2019-01-01 .. 2023-12-31
OOS = GFT days 2024-01-01 .. 2026-10-31 (never used for selection)
"""
import itertools, os, sys, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import intraday as I
import strategies_intraday as S

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
COST = float(os.environ.get("COST_SIDE", "0.0003"))   # 0.03%/side spread+slippage (GFT crypto commission $0)
OOS_START = pd.Timestamp("2024-01-01")

GRIDS = {
    "F1_orb": (S.orb, dict(session=["gft17", "asia00", "lon08", "ny0930"], range_min=[15, 30, 60],
                           stop_mode=["opp", "mid"], trend=["none", "ema20"])),
    "F2_momentum": (S.momentum, dict(t_ny=[(3, 0), (8, 0), (10, 0), (12, 0), (14, 0)],
                                     thresh_atr=[0.0, 0.25, 0.5], stop_atr=[0.5, 1.0])),
    "F3_pdhl": (S.pdhl_breakout, dict(end_ny=[(12, 0), (16, 0)], stop_atr=[0.3, 0.5, 1.0],
                                      trend=["none", "ema20"])),
    "F4_fade": (S.fade, dict(k_atr=[0.5, 0.75, 1.0, 1.5], deadline_ny=[(8, 0), (12, 0), (15, 0)],
                             target_mode=["open", "half"], stop_atr=[0.5, 1.0])),
    "F5_pullback": (S.pullback, dict(ema=["ema20", "ema50"], rsi_n=[3, 6], rsi_thr=[10, 20],
                                     stop_atr=[0.5, 1.0])),
    "F6_hour": (S.hour_of_day, dict(hour_utc=list(range(0, 24, 2)), side_=[1, -1], stop_atr=[1.0])),
}


def main():
    Ms, closes = {}, {}
    for s in SYMS:
        df = I.load(os.path.join(ROOT, "data", "crypto", f"{s}_5m.parquet"))
        Ms[s] = I.build(df); closes[s] = df["close"].to_numpy()
    rows, trades_store = [], {}
    for fam, (fn, grid) in GRIDS.items():
        keys = list(grid)
        for combo in itertools.product(*[grid[k] for k in keys]):
            p = dict(zip(keys, combo))
            allt = []
            for s in SYMS:
                kw = dict(p)
                if fam == "F5_pullback":
                    kw["close_series"] = closes[s]
                t = fn(Ms[s], cost=COST, **kw)
                t["sym"] = s
                allt.append(t)
            t = pd.concat(allt, ignore_index=True)
            pid = fam + " " + json.dumps(p)
            trades_store[pid] = t
            isd, oos = t[t.day < OOS_START], t[t.day >= OOS_START]
            r = {"family": fam, "params": json.dumps(p)}
            for tag, x in (("is", isd), ("oos", oos)):
                for k, v in I.stats(x).items():
                    r[f"{tag}_{k}"] = v
            rows.append(r)
    res = pd.DataFrame(rows)
    out = os.path.join(ROOT, "reports"); os.makedirs(out, exist_ok=True)
    res.to_csv(os.path.join(out, f"intraday_grid_cost{COST}.csv"), index=False)
    pd.to_pickle(trades_store, os.path.join(ROOT, "data", f"intraday_trades_cost{COST}.pkl"))
    print(f"configs tested: {len(res)}  cost/side={COST}")
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
    cols = ["family", "params", "is_n", "is_wr", "is_pf", "is_avgR", "oos_n", "oos_wr", "oos_pf", "oos_avgR", "oos_maxddR"]
    # selection on IS only: best IS PF per family with >= 200 IS trades
    sel = res[res.is_n >= 200].sort_values("is_pf", ascending=False).groupby("family").head(1)
    print("\n== IS-selected best config per family (OOS is the honest number) ==")
    print(sel[cols].round(3).to_string(index=False))
    print("\n== Configs meeting PF>=3 & WR>=60% & n>=100 ==")
    for tag in ("is", "oos"):
        m = res[(res[f"{tag}_pf"] >= 3) & (res[f"{tag}_wr"] >= 0.6) & (res[f"{tag}_n"] >= 100)]
        print(f"  {tag.upper()}: {len(m)}")
    print("\n== Highest OOS PF among configs with OOS PF>=1 in IS too (for context only) ==")
    both = res[(res.is_pf > 1.1) & (res.is_n >= 200)].sort_values("oos_pf", ascending=False).head(10)
    print(both[cols].round(3).to_string(index=False))
    print("\n== Highest win rates (IS) and their PF ==")
    print(res[res.is_n >= 200].sort_values("is_wr", ascending=False).head(8)[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
