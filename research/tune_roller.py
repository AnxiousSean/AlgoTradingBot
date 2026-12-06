# ROLLER: crypto version of the "RSI Rollercoaster" idea, tuned the honest way.
#
#   5-minute BTC bars, 24/7.
#   Trend:  close above SMA(trend) -> longs only; below -> shorts only.
#   Entry:  RSI(14) below `lo` (long) / above 100-lo (short), only while the market
#           is calm: ATR(14) < calm x its 100-bar average.
#   Exits:  RSI back through `exit_rsi` (50+ for longs, 50- for shorts) at a bar
#           close, hard stop `stop` x ATR, or a time limit of `hold` bars.
#   Entry at the next bar's open; stop checked on each bar's high/low (stop
#   assumed first); costs 0.04% of price round trip (1.5x = 0.06%).
#
# Tuning uses IN-SAMPLE data only (before 2024-02-19). The pick is the setting with
# the best NEIGHBOURHOOD in-sample (median PF of it and its +-1-step neighbours),
# not the single best cell, so a lucky spike is not chosen. Out-of-sample is then
# looked at once for the chosen setting. Year-by-year results are shown too.
import itertools
import numpy as np
import pandas as pd
from numba import njit

SPLIT = pd.Timestamp("2024-02-19")
COST = 0.0004
GRID = dict(lo=[20, 25, 30, 35], exit_rsi=[50, 55, 60], stop=[1.5, 2.0, 3.0, 4.0],
            hold=[12, 24, 48], trend=[100, 200, 400], calm=[1.25, 1.5, 2.0])


def bars5(path="data/BTC_1m.csv"):
    df = pd.read_csv(path, parse_dates=["datetime"], index_col="datetime")
    df = df[~df.index.duplicated()].sort_index()
    g = df.resample("5min", label="right", closed="right")
    return pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                         "close": g.close.last()}).dropna()


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).fillna(50)


@njit(cache=True)
def sim(op, hi, lo, cl, r, atr, sma, calm_ok, lo_lvl, exit_lvl, stop_mult, hold, cost, rand):
    n = len(cl)
    out_i = np.empty(n, np.int64)
    out_r = np.empty(n, np.float64)
    out_h = np.empty(n, np.int64)
    k = 0
    i = 1
    seed = 12345
    while i < n - 2:
        side = 0
        if calm_ok[i] and atr[i] > 0:
            if cl[i] > sma[i] and r[i] < lo_lvl:
                side = 1
            elif cl[i] < sma[i] and r[i] > 100 - lo_lvl:
                side = -1
        if side == 0:
            i += 1
            continue
        if rand:
            seed = (seed * 1103515245 + 12345) % 2147483648
            side = 1 if seed % 2 == 0 else -1
        e = i + 1
        px = op[e]
        sd = stop_mult * atr[i]
        stop = px - side * sd
        exit_px = cl[min(e + hold - 1, n - 1)]
        j = e
        last = min(e + hold - 1, n - 1)
        done = False
        while j <= last:
            if side > 0 and lo[j] <= stop:
                exit_px = min(op[j], stop); done = True; break
            if side < 0 and hi[j] >= stop:
                exit_px = max(op[j], stop); done = True; break
            if (side > 0 and r[j] > exit_lvl) or (side < 0 and r[j] < 100 - exit_lvl):
                exit_px = cl[j]; done = True; break
            j += 1
        if not done:
            j = last
            exit_px = cl[last]
        out_i[k] = i
        out_r[k] = (side * (exit_px - px) - cost * px) / sd
        out_h[k] = j - e + 1
        k += 1
        i = j + 1
    return out_i[:k], out_r[:k], out_h[:k]


def prep(b):
    c = b.close
    tr = pd.concat([b.high - b.low, (b.high - c.shift()).abs(), (b.low - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    feats = {"r": rsi(c).values, "atr": atr.fillna(0).values, "atr_avg": atr.rolling(100).mean().values}
    for t in GRID["trend"]:
        feats["sma%d" % t] = c.rolling(t).mean().fillna(np.inf).values
    return feats


def run(b, F, p, cost, rand=False):
    calm_ok = np.nan_to_num(F["atr"] < p["calm"] * F["atr_avg"], nan=False).astype(np.bool_)
    sma = F["sma%d" % p["trend"]]
    ii, r, h = sim(b.open.values, b.high.values, b.low.values, b.close.values, F["r"], F["atr"], sma,
                   calm_ok, float(p["lo"]), float(p["exit_rsi"]), float(p["stop"]), int(p["hold"]), cost, rand)
    return pd.DataFrame({"t": b.index[ii], "R": r, "bars": h})


def pf(r):
    w, l = r[r > 0].sum(), -r[r <= 0].sum()
    return w / l if l > 0 else np.inf


def stats(t):
    r = t.R.values
    if len(r) == 0:
        return dict(n=0, pf=0, win=0, exp=0)
    return dict(n=len(r), pf=pf(r), win=100 * (r > 0).mean(), exp=r.mean(),
                aw=r[r > 0].mean() if (r > 0).any() else 0, al=r[r <= 0].mean() if (r <= 0).any() else 0,
                hold=5 * np.median(t.bars))


def main():
    b = bars5()
    F = prep(b)
    keys = list(GRID)
    combos = list(itertools.product(*[GRID[k] for k in keys]))
    print(len(b), "5m bars;", len(combos), "settings", flush=True)
    res = {}
    for c in combos:
        p = dict(zip(keys, c))
        t = run(b, F, p, 1.5 * COST)
        t = t[t.t < SPLIT]
        res[c] = (pf(t.R.values) if len(t) else 0, len(t))
    # neighbourhood score: median PF over the cell and its +-1-step neighbours on each axis
    idx = {k: {v: i for i, v in enumerate(GRID[k])} for k in keys}
    score = {}
    for c, (p_, n) in res.items():
        vals = [p_]
        for a, k in enumerate(keys):
            i = idx[k][c[a]]
            for d in (-1, 1):
                if 0 <= i + d < len(GRID[k]):
                    cc = list(c); cc[a] = GRID[k][i + d]
                    vals.append(res[tuple(cc)][0])
        score[c] = (np.median(vals), p_, n)
    elig = {c: v for c, v in score.items() if v[2] >= 1500}      # need plenty of in-sample trades
    best = max(elig, key=lambda c: elig[c][0])
    P = dict(zip(keys, best))
    top_raw = sorted(res.items(), key=lambda kv: -kv[1][0])[:5]
    print("chosen", P, score[best], flush=True)

    L = ["# ROLLER (crypto RSI Rollercoaster) - tuning report", "",
         f"Binance BTCUSDT, 5-minute bars, 24/7, {b.index[0]:%Y-%m-%d} to {b.index[-1]:%Y-%m-%d}. "
         f"Tuned on in-sample only (before {SPLIT:%Y-%m-%d}); out-of-sample looked at once, after the choice. "
         "Costs 0.04% round trip; tuning and main results at 1.5x (0.06%).", "",
         "Rules: trend = close vs SMA(trend); long when RSI(14) < lo in an uptrend, short when RSI > 100-lo in a downtrend; "
         "only when ATR(14) < calm x its 100-bar average. Exit when RSI crosses exit_rsi (100-exit_rsi for shorts), "
         "at a stop of stop x ATR(14), or after hold bars.", "",
         f"Grid: {GRID} = {len(combos)} settings. Choice = best in-sample NEIGHBOURHOOD (median PF of the setting and "
         "its one-step neighbours), at least 1,500 in-sample trades.", "",
         f"**Chosen: {P}** (neighbourhood median PF {score[best][0]:.2f}, own in-sample PF {score[best][1]:.2f}, "
         f"{score[best][2]} trades).", "",
         "Best 5 single settings in-sample (for comparison; not chosen because a lone peak is usually luck):", ""]
    for c, (p_, n) in top_raw:
        L.append(f"- {dict(zip(keys, c))}: PF {p_:.2f}, {n} trades, neighbourhood {score[c][0]:.2f}")
    L += ["", "## Chosen setting", "",
          "| Period | Costs | Trades | Trades/day | Win % | Avg win R | Avg loss R | Exp. R | PF | Median hold min |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for per, m in (("In-sample", lambda t: t.t < SPLIT), ("Out-of-sample", lambda t: t.t >= SPLIT)):
        for lab, cm in (("0x", 0), ("1x", 1), ("1.5x", 1.5)):
            t = run(b, F, P, cm * COST); t = t[m(t)]
            s = stats(t)
            days = max(1, (t.t.max() - t.t.min()).days)
            L.append(f"| {per} | {lab} | {s['n']} | {s['n'] / days:.1f} | {s['win']:.1f} | {s['aw']:.2f} | {s['al']:.2f} | "
                     f"{s['exp']:+.3f} | {s['pf']:.2f} | {s['hold']:.0f} |")
    L += ["", "## Real signal vs random direction (same entries, stops and exits; 1x costs)", ""]
    for per, m in (("In-sample", lambda t: t.t < SPLIT), ("Out-of-sample", lambda t: t.t >= SPLIT)):
        real = run(b, F, P, COST); real = real[m(real)]
        rnd = run(b, F, P, COST, rand=True); rnd = rnd[m(rnd)]
        L.append(f"- {per}: real {real.R.mean():+.3f} R (PF {pf(real.R.values):.2f}), random {rnd.R.mean():+.3f} R (PF {pf(rnd.R.values):.2f})")
    L += ["", "## Year by year (chosen setting, 1.5x costs)", "", "| Year | Trades | Win % | PF | Exp. R | Sample |", "|---|---:|---:|---:|---:|---|"]
    t = run(b, F, P, 1.5 * COST)
    for y, g in t.groupby(t.t.dt.year):
        s = stats(g)
        L.append(f"| {y} | {s['n']} | {s['win']:.1f} | {s['pf']:.2f} | {s['exp']:+.3f} | {'out' if g.t.min() >= SPLIT else 'in'} |")
    L += ["", "## Out-of-sample PF of every setting (for transparency, NOT used to choose)", ""]
    oos = []
    for c in combos:
        tt = run(b, F, dict(zip(keys, c)), 1.5 * COST); tt = tt[tt.t >= SPLIT]
        oos.append(pf(tt.R.values) if len(tt) else 0)
    oos = np.array(oos)
    rank = (oos < oos[combos.index(best)]).mean() * 100
    L.append(f"- median {np.median(oos):.2f}, 10th pct {np.percentile(oos, 10):.2f}, 90th pct {np.percentile(oos, 90):.2f}, "
             f"share of settings with PF > 1: {100 * (oos > 1).mean():.0f}%; the chosen setting beats {rank:.0f}% of them.")
    is_pf = np.array([res[c][0] for c in combos])
    L.append(f"- correlation between in-sample and out-of-sample PF across settings: {np.corrcoef(is_pf, oos)[0, 1]:.2f} "
             "(near 0 = in-sample ranking says little about the future)")
    open("reports/roller_tuning.md", "w").write("\n".join(L) + "\n")
    pd.to_pickle(P, "reports/roller_chosen.pkl")
    print("\n".join(L))


if __name__ == "__main__":
    main()
