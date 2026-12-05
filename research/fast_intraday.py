# Fast day-by-day research engine for US-session strategies (NAS100, SPX500, BTC).
# It is a quick screen, NOT the final test: anything that survives here must be
# re-run through the real bot (run_research.py harness) before it is trusted.
#
# Conventions (same as the bot harness):
#  - input CSV: 1-minute bars stamped at bar CLOSE, UTC
#  - session 09:30-16:00 New York; everything closed on the 15:59 bar
#  - entry stop orders fill at max(open, level); if the fill bar also touches the
#    stop, the trade is counted as stopped (conservative)
#  - costs: round trip as a fraction of price; 1.5x is the acceptance case
#  - results in R (1R = entry-to-stop distance); risk per trade is applied later
import argparse
import numpy as np
import pandas as pd

SPLIT = pd.Timestamp("2022-01-25")      # same in/out-of-sample split as the NAS research
COSTS = {"NAS100": 2.5 / 30000, "SPX500": 0.5 / 5000, "BTC": 0.0004}
FILES = {"NAS100": "data/NAS100_1m_all.csv", "SPX500": "data/SPX500_1m_all.csv", "BTC": "data/BTC_1m.csv"}
NBARS = 390


def load_days(market):
    df = pd.read_csv(FILES[market], usecols=[0, 1, 2, 3, 4], parse_dates=["datetime"])
    t = (df["datetime"] - pd.Timedelta(minutes=1)).dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    mins = t.dt.hour * 60 + t.dt.minute - 570
    keep = (mins >= 0) & (mins < NBARS) & (t.dt.dayofweek < 5)
    df = df[keep].copy()
    df["day"] = t[keep].dt.tz_localize(None).dt.normalize()
    df["m"] = mins[keep]
    days = np.sort(df["day"].unique())
    di = np.searchsorted(days, df["day"].values)
    mats = {}
    for k in ("open", "high", "low", "close"):
        a = np.full((len(days), NBARS), np.nan)
        a[di, df["m"].values] = df[k].values
        mats[k] = a
    cover = np.isfinite(mats["close"]).mean(axis=1)
    ok = cover >= 0.9
    days = days[ok]
    for k in mats:
        mats[k] = mats[k][ok]
    # fill small gaps: a missing bar = flat bar at the previous close
    c = pd.DataFrame(mats["close"]).ffill(axis=1).bfill(axis=1).values
    for k in ("open", "high", "low"):
        a = mats[k]
        mats[k] = np.where(np.isfinite(a), a, c)
    mats["close"] = c
    return pd.DatetimeIndex(days), mats


def daily_features(days, M):
    o, h, l, c = M["open"], M["high"], M["low"], M["close"]
    dh, dl, dc, do = h.max(1), l.min(1), c[:, -1], o[:, 0]
    pc = np.r_[np.nan, dc[:-1]]
    tr = np.nanmax(np.vstack([dh - dl, np.abs(dh - pc), np.abs(dl - pc)]), axis=0)
    atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().shift(1).values   # known before today
    atr_pct = atr / np.r_[np.nan, dc[:-1]]
    atr_med = pd.Series(atr_pct).rolling(252, min_periods=120).median().values
    sma20 = pd.Series(dc).rolling(20).mean().shift(1).values
    return dict(pc=pc, atr=atr, atr_pct=atr_pct, atr_med=atr_med, sma20=sma20, do=do)


def run_trade(M, d, side, start, entry_level, stop, exit_bar=NBARS - 1, target=None, stop_entry=True):
    # Returns (entry_px, exit_px, reason) or None if never filled.
    o, h, l, c = M["open"][d], M["high"][d], M["low"][d], M["close"][d]
    fill = None
    for j in range(start, exit_bar + 1):
        if fill is None:
            if not stop_entry:
                px = o[j]
            elif side > 0 and h[j] >= entry_level:
                px = max(o[j], entry_level)
            elif side < 0 and l[j] <= entry_level:
                px = min(o[j], entry_level)
            else:
                continue
            fill = px
            if (side > 0 and (l[j] <= stop or px <= stop)) or (side < 0 and (h[j] >= stop or px >= stop)):
                return fill, (stop if (side > 0 and px > stop) or (side < 0 and px < stop) else px), "STOP_IN_FILL_BAR"
            continue
        if side > 0 and l[j] <= stop:
            return fill, min(o[j], stop), "STOP"
        if side < 0 and h[j] >= stop:
            return fill, max(o[j], stop), "STOP"
        if target is not None:
            if side > 0 and h[j] >= target:
                return fill, max(o[j], target), "TARGET"
            if side < 0 and l[j] <= target:
                return fill, min(o[j], target), "TARGET"
    if fill is None:
        return None
    return fill, c[exit_bar], "SESSION_END"


def strat_orb(days, M, F, minutes=5, filt=None, rng=None, atr_stop=None):
    o, h, l, c = M["open"], M["high"], M["low"], M["close"]
    out = []
    ranges = []
    for d in range(len(days)):
        hi, lo = h[d, :minutes].max(), l[d, :minutes].min()
        op, cl = o[d, 0], c[d, minutes - 1]
        r = hi - lo
        hist = ranges[-20:]
        ranges.append(r)
        if r <= 0 or abs(cl - op) < 0.10 * r or len(hist) < 20:
            continue
        if r < np.percentile(hist, 20) or r > np.percentile(hist, 90):
            continue
        side = 1 if cl > op else -1
        if rng is not None:
            side = rng.choice([-1, 1])
        if filt is not None and not filt(d, side):
            continue
        tick = 0.01 if hi > 1000 else 0.001
        level = hi + tick if side > 0 else lo - tick
        stop = lo if side > 0 else hi
        if atr_stop is not None and np.isfinite(F["atr"][d]):
            stop = level - side * atr_stop * F["atr"][d]
        res = run_trade(M, d, side, minutes, level, stop)
        if res:
            out.append((d, side, res[0], stop, res[1], res[2]))
    return out


def strat_intraday_momentum(days, M, F, rng=None):
    # Gao, Han, Li & Zhou (JFE 2018): return from previous close to 10:00 predicts
    # the last half hour. Enter 15:30 in that direction, exit on the 15:59 bar.
    c = M["close"]
    out = []
    for d in range(1, len(days)):
        pc, atr = F["pc"][d], F["atr"][d]
        if not (np.isfinite(pc) and np.isfinite(atr)):
            continue
        r1 = c[d, 29] / pc - 1
        if r1 == 0:
            continue
        side = 1 if r1 > 0 else -1
        if rng is not None:
            side = rng.choice([-1, 1])
        entry_bar = 360
        px = M["open"][d, entry_bar]
        stop = px - side * 0.10 * atr
        res = run_trade(M, d, side, entry_bar, None, stop, stop_entry=False)
        if res:
            out.append((d, side, res[0], stop, res[1], res[2]))
    return out


def to_frame(trades, days, cost_frac, mult=1.0):
    if not trades:
        return pd.DataFrame(columns=["day", "R"])
    t = pd.DataFrame(trades, columns=["d", "side", "entry", "stop", "exit", "why"])
    risk = (t.entry - t.stop).abs()
    t = t[risk > 0]
    risk = risk[risk > 0]
    t["R"] = (t.side * (t.exit - t.entry) - mult * cost_frac * t.entry) / risk
    t["day"] = days[t.d.values]
    return t


def metrics(t, risk_pct=0.35):
    if len(t) == 0:
        return dict(n=0)
    r = t.R.values
    w, ls = r[r > 0], r[r <= 0]
    pf = w.sum() / -ls.sum() if ls.sum() < 0 else np.inf
    eq = np.cumsum(r * risk_pct)
    dd = np.max(np.maximum.accumulate(np.r_[0, eq])[1:] - eq) if len(eq) else 0
    daily = t.groupby("day").R.sum() * risk_pct
    streak = mx = 0
    for x in r:
        streak = streak + 1 if x <= 0 else 0
        mx = max(mx, streak)
    return dict(n=len(r), win=100 * len(w) / len(r), pf=pf, exp=r.mean(), net=eq[-1], dd=dd,
                worst=-daily.min() if len(daily) else 0, streak=mx)


def monte_carlo(t, all_days, risk_pct=0.35, runs=4000, seed=1):
    # Resample whole trading days (including no-trade days) until +8% (pass) or
    # the bot's -7% total stop; the bot also stops a day at -2.5%.
    day_r = t.groupby("day").R.sum().reindex(all_days, fill_value=0.0).values * risk_pct
    day_r = np.maximum(day_r, -2.5)
    rng = np.random.default_rng(seed)
    passed = failed = 0
    lens = []
    for _ in range(runs):
        eq = 0.0
        for k in range(1500):
            eq += day_r[rng.integers(len(day_r))]
            if eq >= 8.0:
                passed += 1; lens.append(k + 1); break
            if eq <= -7.0:
                failed += 1; break
    return 100 * passed / runs, 100 * failed / runs, (int(np.median(lens)) if lens else None)


STRATS = {
    "ORB5": lambda D, M, F, rng=None: strat_orb(D, M, F, 5, rng=rng),
    "ORB5_VOLREGIME": lambda D, M, F, rng=None: strat_orb(
        D, M, F, 5, rng=rng, filt=lambda d, s: np.isfinite(F["atr_med"][d]) and F["atr_pct"][d] >= F["atr_med"][d]),
    "ORB5_TREND": lambda D, M, F, rng=None: strat_orb(
        D, M, F, 5, rng=rng, filt=lambda d, s: np.isfinite(F["sma20"][d]) and s * (F["do"][d] - F["sma20"][d]) > 0),
    "ORB15": lambda D, M, F, rng=None: strat_orb(D, M, F, 15, rng=rng),
    "INTRADAY_MOMENTUM": lambda D, M, F, rng=None: strat_intraday_momentum(D, M, F, rng=rng),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--markets", default="NAS100,BTC")
    ap.add_argument("--out", default="reports/fast_screen.md")
    a = ap.parse_args()
    lines = ["# Fast screen of intraday edges", "",
             "Quick day-by-day engine (fast_intraday.py), US session 09:30-16:00 NY, exit 15:59. "
             f"In-sample before {SPLIT:%Y-%m-%d}, out-of-sample after. Costs: NAS100 2.5 pts at 30,000, "
             "SPX500 0.5 pt at 5,000, BTC 0.04% (all round trip, scaled with price); main columns at 1.5x. "
             "Risk 0.35% per trade for the money columns. Monte Carlo resamples whole days to +8% or the bot's -7% stop. "
             "All rules written before any result was seen; RANDOM = same days and stops with a coin-flip side (mean of 3 seeds).", ""]
    all_trades = {}
    for mk in a.markets.split(","):
        days, M = load_days(mk)
        F = daily_features(days, M)
        print(mk, len(days), "days", days[0].date(), days[-1].date(), flush=True)
        for sname, fn in STRATS.items():
            tr = fn(days, M, F)
            rnd = [fn(days, M, F, rng=np.random.default_rng(s)) for s in (1, 2, 3)]
            for per in ("IS", "OOS"):
                sel = (days < SPLIT) if per == "IS" else (days >= SPLIT)
                pdays = days[sel]
                t15 = to_frame(tr, days, COSTS[mk], 1.5); t15 = t15[t15.day.isin(pdays)]
                t10 = to_frame(tr, days, COSTS[mk], 1.0); t10 = t10[t10.day.isin(pdays)]
                t0 = to_frame(tr, days, COSTS[mk], 0.0); t0 = t0[t0.day.isin(pdays)]
                rr = []
                for x in rnd:
                    tx = to_frame(x, days, COSTS[mk], 1.0)
                    rr.append(tx[tx.day.isin(pdays)].R.mean())
                m15, m10, m0 = metrics(t15), metrics(t10), metrics(t0)
                mc = monte_carlo(t15, pdays) if per == "OOS" and len(t15) else (None, None, None)
                all_trades[(mk, sname, per)] = (t15, pdays)
                print(mk, sname, per, m15, mc, flush=True)
                lines_key = (mk, per)
                all_trades.setdefault(("rows", per), []).append(
                    (mk, sname, m0, m10, m15, np.mean(rr), mc))
    for per, title in (("OOS", "Out-of-sample"), ("IS", "In-sample")):
        lines += [f"## {title}", "",
                  "| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for mk, sname, m0, m10, m15, rnd, mc in all_trades[("rows", per)]:
            if m15.get("n", 0) == 0:
                lines.append(f"| {mk} | {sname} | 0 |"); continue
            mcs = f"{mc[0]:.1f} | {mc[1]:.1f} | {mc[2]}" if mc[0] is not None else "- | - | -"
            lines.append(f"| {mk} | {sname} | {m15['n']} | {m15['win']:.1f} | {m0['pf']:.2f} | {m10['pf']:.2f} | {m15['pf']:.2f} | "
                         f"{m10['exp']:+.3f} | {rnd:+.3f} | {m15['dd']:.2f} | {m15['worst']:.2f} | {m15['streak']} | {mcs} |")
        lines.append("")
    open(a.out, "w").write("\n".join(lines) + "\n")
    pd.to_pickle({k: v for k, v in all_trades.items() if k[0] != "rows"}, a.out.replace(".md", ".pkl"))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
