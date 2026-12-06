"""GFT 2-Step GOAT challenge simulator for the PDB portfolio (4 coins, one bot each).

Daily representation (R = one trade's initial risk):
  dE    equity change over the day (realized + open marks)
  low   lowest equity in the day relative to the previous day's close equity.
        Conservative: every active trade's worst point is assumed simultaneous.
  dBal  realized R that day (balance change)
Dollars: R x risk$ where risk$ = balance at day start x risk% x drawdown scale.

GFT rules: daily base = max(balance, equity) at the 17:00 NY reset; breach if equity
< base x 0.96, or equity < 0.90 x initial. Pass: equity >= target and >= 3 profitable
days (realized >= 0.5% of initial). PropGuard: hard daily stop at -2.5% of base
(modelled as closing at -2.6%), floor halt at -7% of initial, drawdown scaling
(-2% x0.75, -4% x0.5) and halt at -6% from peak balance, target lock.
"""
import numpy as np, pandas as pd

START = 5000.0


def daily_table(trades_by_sym, recs_by_sym, days, paths=None):
    """Combine per-symbol trades/records into one row per calendar day (R units)."""
    real = pd.Series(0.0, index=days); lows = pd.Series(0.0, index=days)
    mark = pd.Series(0.0, index=days)
    for s in trades_by_sym:
        t, r = trades_by_sym[s], recs_by_sym[s]
        if len(r) == 0:
            continue
        r = r.merge(t[["R"]], left_on="trade", right_index=True)
        cl = r[r.closed]
        real = real.add(cl.groupby("day")["R"].sum(), fill_value=0)
        lows = lows.add(r.groupby("day")["minR"].sum(), fill_value=0)
        op = r[~r.closed]
        mark = mark.add(op.groupby("day")["markR"].sum(), fill_value=0)
    real, lows, mark = real.reindex(days, fill_value=0), lows.reindex(days, fill_value=0), mark.reindex(days, fill_value=0)
    bal = real.cumsum()
    eq = bal + mark
    eq_prev = eq.shift(1).fillna(0); bal_prev = bal.shift(1).fillna(0)
    low_abs = bal_prev + lows          # realized so far + every active trade at its worst
    if paths is not None:     # exact portfolio intraday low from aligned 5-minute paths
        tot = None
        for s in paths:
            pm = pd.DataFrame(paths[s][1], index=paths[s][0]).reindex(days, fill_value=0.0)
            tot = pm if tot is None else tot + pm
        low_rel = np.minimum(np.minimum(tot.min(axis=1).to_numpy(), 0), (eq - eq_prev).to_numpy())
        low_rel = pd.Series(low_rel, index=days)
    else:
        low_rel = np.minimum(np.minimum(low_abs - eq_prev, 0), eq - eq_prev)
    return pd.DataFrame({"dE": eq - eq_prev, "low": low_rel, "dBal": real}, index=days)


def simulate_paths(dE, low, dBal, risk_pct, target_pct, guard=True, phases=(8.0, 6.0), max_days=None, dd_halt=True, deep_step=False):
    """Vectorised over paths. Inputs are (P, T) arrays in R units.
    Returns dict of outcome arrays per path."""
    P, T = dE.shape
    res_phase = np.zeros(P, dtype=int)            # phases passed
    status = np.zeros(P, dtype=int)               # 0 running, 1 passed all, 2 breached, 3 halted
    days_p1 = np.full(P, -1); days_all = np.full(P, -1)
    worst_day = np.zeros(P)
    for ph_i, tgt in enumerate(phases):
        pass
    bal = np.full(P, START); eq = np.full(P, START); peak = np.full(P, START)
    pdays = np.zeros(P, dtype=int); start_t = np.zeros(P, dtype=int)
    for t in range(T):
        run = status == 0
        if not run.any():
            break
        base = np.maximum(bal, eq)
        dd = (peak - bal) / peak
        scale = np.where(dd >= 0.04, 0.5, np.where(dd >= 0.02, 0.75, 1.0))
        if deep_step:
            scale = np.where(dd >= 0.06, 0.25, scale)
        r = bal * risk_pct / 100.0 * scale
        lowd = eq + low[:, t] * r
        eq_end = eq + dE[:, t] * r
        bal_end = bal + dBal[:, t] * r
        if guard:
            hit = lowd <= base * (1 - 0.025)
            lowd = np.where(hit, np.maximum(lowd, base * (1 - 0.026)), lowd)
            eq_end = np.where(hit, base * (1 - 0.026), eq_end)
            bal_end = np.where(hit, eq_end, bal_end)
        day_loss = (base - lowd) / base
        worst_day = np.where(run, np.maximum(worst_day, day_loss), worst_day)
        breach = run & ((lowd < base * 0.96) | (lowd < START * 0.90))
        ddh = ((np.maximum(peak, bal_end) - bal_end) / np.maximum(peak, bal_end) >= 0.06) if dd_halt else False
        halted = run & ~breach & guard & ((lowd <= START * 0.93) | ddh)
        profit_day = (bal_end - bal) >= 0.005 * START
        pdays = np.where(run & profit_day, pdays + 1, pdays)
        bal, eq = np.where(run, bal_end, bal), np.where(run, eq_end, eq)
        peak = np.maximum(peak, bal)
        status = np.where(breach, 2, np.where(halted, 3, status))
        tgt = np.where(res_phase == 0, phases[0], phases[-1])
        passed = (status == 0) & (eq >= START * (1 + tgt / 100.0)) & (pdays >= 3)
        if passed.any():
            k = passed
            days_p1 = np.where(k & (res_phase == 0), t - start_t + 1, days_p1)
            done = k & (res_phase == len(phases) - 1)
            days_all = np.where(done, t + 1, days_all)
            status = np.where(done, 1, status)
            nxt = k & ~done
            res_phase = np.where(k, res_phase + 1, res_phase)
            # next phase: fresh account
            bal = np.where(nxt, START, bal); eq = np.where(nxt, START, eq); peak = np.where(nxt, START, peak)
            pdays = np.where(nxt, 0, pdays); start_t = np.where(nxt, t + 1, start_t)
    return dict(phases_passed=res_phase, status=status, days_p1=days_p1, days_all=days_all, worst_day=worst_day,
                final_eq=eq, final_bal=bal, peak=peak)


def block_bootstrap(table, n_paths, horizon, rng, bmin=5, bmax=10):
    v = table[["dE", "low", "dBal"]].to_numpy()
    N = len(v)
    out = np.empty((n_paths, horizon, 3))
    for p in range(n_paths):
        t = 0
        while t < horizon:
            L = rng.integers(bmin, bmax + 1); s = rng.integers(0, N - L)
            k = min(L, horizon - t)
            out[p, t:t + k] = v[s:s + k]; t += k
    return out[..., 0], out[..., 1], out[..., 2]


def summarize(o):
    P = len(o["status"])
    d1 = o["days_p1"][o["days_p1"] > 0]; da = o["days_all"][o["days_all"] > 0]
    return dict(p_pass_p1=(o["phases_passed"] >= 1).mean(), p_pass_both=(o["status"] == 1).mean(),
                p_breach=(o["status"] == 2).mean(), p_halt=(o["status"] == 3).mean(),
                p_unresolved=(o["status"] == 0).mean(),
                med_days_p1=float(np.median(d1)) if len(d1) else np.nan,
                med_days_both=float(np.median(da)) if len(da) else np.nan,
                worst_day_p95=float(np.percentile(o["worst_day"], 95)), worst_day_max=float(o["worst_day"].max()))
