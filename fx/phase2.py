"""Phase 2 runner: control D, baselines A/B/C, small IN-SAMPLE grids (2017-2022 only).

Every run is one pair on its own $25k account with the full PropGuard EXCEPT the two permanent
halts (-6% drawdown halt, account floor): those switch a strategy off for good and would hide
whether it has an edge. The Phase 3 prop simulator applies them.

    python -m fx.phase2 control | baseline | grid A..G | select [cands]
Outputs: reports/fx/phase2/*.csv
"""
import datetime as dt
import itertools
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import config as C  # noqa: E402
from fx import costs as K  # noqa: E402

OUT = os.path.join(C.REPORTS, "phase2")
IS_START, IS_END = "2017-01-01", "2023-01-01"
RESEARCH_GUARD = dict(DD_HALT_PCT=1e9, FLOOR_PCT=100.0)
MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "EURGBP", "AUDCAD"]

CANDS = {
    "A": dict(cls="TrendPullback", tf="H1", pairs=MAJORS, warm=60,
              grid=dict(adx_min=[15, 20, 25], pb_atr=[0.3, 0.5, 0.8], chand_atr=[2.0, 2.5, 3.5], time_bars=[24, 48, 96])),
    "B": dict(cls="Donchian", tf="H4", pairs=MAJORS, warm=200,
              grid=dict(entry_n=[20, 40, 55, 80], exit_n=[10, 20, 30], stop_atr=[1.5, 2.0, 3.0])),
    "C": dict(cls="QuietMR", tf="M15", pairs=["EURGBP", "AUDCAD"], warm=30,
              grid=dict(bb_dev=[2.0, 2.2, 2.5], adx_max=[15, 20, 25], stop_atr=[1.0, 2.0, 3.0])),
    "D": dict(cls="LondonBreakout", tf="M15", pairs=MAJORS, warm=10, grid={}),
    # second round (H4, multi-day holds)
    "E": dict(cls="WeeklyMomentum", tf="H4", pairs=MAJORS, warm=365,
              grid=dict(lookback_d=[20, 60, 120, 240], stop_atr=[4.0, 6.0, 9.0])),
    "F": dict(cls="TrendRSI2", tf="H4", pairs=MAJORS, warm=150,
              grid=dict(rsi_th=[5.0, 10.0, 20.0], trend_n=[100, 200, 400], stop_atr=[2.0, 3.0, 4.5], time_bars=[6, 12, 24])),
    "G": dict(cls="WeekRangeBreakout", tf="H4", pairs=MAJORS, warm=80,
              grid=dict(buf_atr=[0.0, 0.25, 0.5], stop_atr=[2.0, 3.0, 4.5], filt=[0, 1])),
}


def metrics(tr, eq=None):
    n = len(tr)
    if n == 0:
        return dict(trades=0, pf=np.nan, avg_r=np.nan, net=0.0, win=np.nan, max_dd_pct=np.nan, worst_day_pct=np.nan)
    pnl = tr.pnl_net
    gw, gl = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    m = dict(trades=n, pf=gw / gl if gl > 0 else np.inf, avg_r=tr.R.mean(), net=pnl.sum(),
             win=(pnl > 0).mean(), r_se=tr.R.std() / np.sqrt(n), swap=tr.swap.sum(), comm=tr.commission.sum())
    if eq is not None and len(eq):
        peak = eq.equity.cummax()
        m["max_dd_pct"] = 100 * ((peak - eq.equity_low) / peak).max()
        day = eq.equity_low.groupby(eq.index.date).min()
        prev = eq.equity.groupby(eq.index.date).last().shift(1).fillna(25000.0)
        m["worst_day_pct"] = 100 * ((prev - day) / 25000.0).max()
    return m


def run_one(job):
    """job = (cand, pair, params, cost_name, start, end, extra) -> (job, metrics, trades df)."""
    from fx import bt_harness as H
    from fx import strategies as S
    cand, pair, params, cost_name, start, end, extra = job
    spec = CANDS[cand]
    p = dict(params)
    p.update(extra or {})
    p["guard_cfg"] = dict(RESEARCH_GUARD)
    r = H.run(getattr(S, spec["cls"]), pair, spec["tf"], start, end, params=p,
              costs=getattr(K, cost_name), warmup_days=spec["warm"])
    tr = r["trades"]
    if len(tr):
        tr = tr[tr.entry_dt >= pd.Timestamp(start)]
    m = metrics(tr, r["equity"])
    m["skips"] = json.dumps(r["strategy"].skips)
    return job, m, tr


def _pool(jobs):
    with Pool(4) as pool:
        return pool.map(run_one, jobs, chunksize=1)


def _rows(res):
    rows = []
    for (cand, pair, params, cost, s, e, extra), m, _ in res:
        rows.append(dict(cand=cand, pair=pair, cost=cost, extra=json.dumps(extra or {}), **params, **m))
    return pd.DataFrame(rows)


def pooled(trades_list):
    tr = pd.concat([t for t in trades_list if len(t)], ignore_index=True) if any(len(t) for t in trades_list) else pd.DataFrame()
    return metrics(tr) if len(tr) else metrics(pd.DataFrame(columns=["pnl_net", "R"]))


def by_year(tr):
    if not len(tr):
        return {}
    y = pd.to_datetime(tr.entry_dt).dt.year
    return {int(k): round(v.R.mean(), 3) for k, v in tr.groupby(y)}


def cmd_control():
    jobs = [("D", p, {}, c, IS_START, IS_END, None) for p in MAJORS for c in ("DEFAULT", "ZERO")]
    res = _pool(jobs)
    df = _rows(res)
    df.to_csv(os.path.join(OUT, "control_D.csv"), index=False)
    for c in ("DEFAULT", "ZERO"):
        trs = [t for j, m, t in res if j[3] == c]
        pm = pooled(trs)
        print("D pooled %-7s trades %d  PF %.3f  avgR %+.3f (se %.3f)  net $%.0f" % (c, pm["trades"], pm["pf"], pm["avg_r"], pm["r_se"], pm["net"]))
    print(df[["pair", "cost", "trades", "pf", "avg_r", "net", "max_dd_pct", "win"]].round(3).to_string(index=False))
    all_tr = pd.concat([t for j, m, t in res if j[3] == "DEFAULT"])
    print("by year avgR:", by_year(all_tr))


def cmd_baseline():
    jobs = []
    for cand in ("A", "B", "C"):
        for p in CANDS[cand]["pairs"]:
            jobs.append((cand, p, {}, "DEFAULT", IS_START, IS_END, None))
    jobs += [("B", p, {}, "DEFAULT", IS_START, IS_END, dict(weekend_flat=False)) for p in MAJORS]
    res = _pool(jobs)
    df = _rows(res)
    df.to_csv(os.path.join(OUT, "baseline.csv"), index=False)
    for cand, extra in (("A", "{}"), ("B", "{}"), ("B", json.dumps(dict(weekend_flat=False))), ("C", "{}")):
        trs = [t for j, m, t in res if j[0] == cand and json.dumps(j[6] or {}) == extra]
        pm = pooled(trs)
        print("%s %-22s trades %4d  PF %.3f  avgR %+.3f (se %.3f)  net $%.0f  by year %s" % (
            cand, extra, pm["trades"], pm["pf"], pm["avg_r"], pm["r_se"], pm["net"], by_year(pd.concat(trs))))
    print(df[["cand", "pair", "extra", "trades", "pf", "avg_r", "net", "max_dd_pct", "worst_day_pct"]].round(3).to_string(index=False))


def cmd_grid(cand):
    spec = CANDS[cand]
    keys = list(spec["grid"])
    combos = [dict(zip(keys, v)) for v in itertools.product(*spec["grid"].values())]
    jobs = [(cand, p, c, "DEFAULT", IS_START, IS_END, None) for c in combos for p in spec["pairs"]]
    print("%s: %d combos x %d pairs = %d runs" % (cand, len(combos), len(spec["pairs"]), len(jobs)), flush=True)
    res = _pool(jobs)
    df = _rows(res)
    df.to_csv(os.path.join(OUT, "grid_%s_by_pair.csv" % cand), index=False)
    rows = []
    for c in combos:
        trs = [t for j, m, t in res if j[2] == c]
        pm = pooled(trs)
        allt = pd.concat([t for t in trs if len(t)]) if any(len(t) for t in trs) else pd.DataFrame()
        yrs = by_year(allt)
        pos_pairs = sum(1 for j, m, t in res if j[2] == c and m["trades"] and m["avg_r"] > 0)
        rows.append(dict(**c, trades=pm["trades"], pf=pm["pf"], avg_r=pm["avg_r"], r_se=pm.get("r_se"), net=pm["net"],
                         pos_pairs=pos_pairs, pos_years=sum(1 for v in yrs.values() if v > 0), years=json.dumps(yrs)))
    g = pd.DataFrame(rows)
    g.to_csv(os.path.join(OUT, "grid_%s.csv" % cand), index=False)
    print(g.sort_values("avg_r", ascending=False).head(15).round(3).to_string(index=False))


def plateau(cand):
    """Smooth pooled avg R over grid neighbours (one step in one parameter) and pick the centre."""
    spec = CANDS[cand]
    keys = list(spec["grid"])
    g = pd.read_csv(os.path.join(OUT, "grid_%s.csv" % cand))
    idx = {k: {v: i for i, v in enumerate(spec["grid"][k])} for k in keys}
    pos = {tuple(idx[k][r[k]] for k in keys): r for _, r in g.iterrows()}
    sm = []
    for key, r in pos.items():
        nb = [r.avg_r]
        for d in range(len(keys)):
            for s in (-1, 1):
                k2 = list(key)
                k2[d] += s
                if tuple(k2) in pos:
                    nb.append(pos[tuple(k2)].avg_r)
        sm.append(dict(**{k: r[k] for k in keys}, avg_r=r.avg_r, smooth_r=np.mean(nb), min_nb=np.min(nb),
                       trades=r.trades, pf=r.pf, pos_pairs=r.pos_pairs, pos_years=r.pos_years))
    s = pd.DataFrame(sm).sort_values("smooth_r", ascending=False)
    s.to_csv(os.path.join(OUT, "plateau_%s.csv" % cand), index=False)
    return s


def cmd_select():
    for cand in sys.argv[2:] or ("A", "B", "C"):
        if not os.path.exists(os.path.join(OUT, "grid_%s.csv" % cand)):
            continue
        s = plateau(cand)
        print("\n== %s plateau (top 8 by neighbour-smoothed avg R) ==" % cand)
        print(s.head(8).round(3).to_string(index=False))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "control":
        cmd_control()
    elif cmd == "baseline":
        cmd_baseline()
    elif cmd == "grid":
        cmd_grid(sys.argv[2])
    elif cmd == "select":
        cmd_select()
