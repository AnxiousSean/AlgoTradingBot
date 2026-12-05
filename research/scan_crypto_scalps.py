# Fast scan of short-timeframe BTC scalping ideas on Binance BTCUSDT 1-minute data.
# Every candidate's settings are fixed below BEFORE looking at results (common
# textbook / practitioner values). Nothing is tuned on the data.
#
# Exits are simulated on 1-minute bars: entry at the next bar's open, stop active
# immediately, target allowed only after the 2-minute minimum hold, time limit.
# If stop and target are both touched in one bar, the stop is assumed first.
# Costs are a round-trip percentage of price (1x = 0.04%, 1.5x = 0.06%).
# Results are in R (1R = the distance to the stop).
import sys
import numpy as np
import pandas as pd
from numba import njit

DATA = "data/BTC_1m.csv"
SPLIT = pd.Timestamp("2024-02-19")
COST = 0.0004


@njit(cache=True)
def simulate(op, hi, lo, cl, sig, stop_dist, tgt_dist, max_hold, min_hold, cost):
    n = len(cl)
    out_i = np.empty(n, np.int64)
    out_r = np.empty(n, np.float64)
    out_r0 = np.empty(n, np.float64)
    out_h = np.empty(n, np.int64)
    k = 0
    i = 0
    while i < n - 2:
        s = sig[i]
        if s == 0 or not (stop_dist[i] > 0) or not (tgt_dist[i] > 0):
            i += 1
            continue
        e = i + 1
        px = op[e]
        sd = stop_dist[i]
        td = tgt_dist[i]
        if s > 0:
            stop = px - sd
            tgt = px + td
        else:
            stop = px + sd
            tgt = px - td
        exit_px = cl[min(e + max_hold - 1, n - 1)]
        j = e
        last = min(e + max_hold - 1, n - 1)
        while j <= last:
            if s > 0:
                if lo[j] <= stop:
                    exit_px = stop if op[j] > stop else op[j]
                    break
                if j - e >= min_hold and hi[j] >= tgt:
                    exit_px = tgt if op[j] < tgt else op[j]
                    break
            else:
                if hi[j] >= stop:
                    exit_px = stop if op[j] < stop else op[j]
                    break
                if j - e >= min_hold and lo[j] <= tgt:
                    exit_px = tgt if op[j] > tgt else op[j]
                    break
            j += 1
        if j > last:
            j = last
            exit_px = cl[last]
        gross = s * (exit_px - px)
        out_i[k] = i
        out_r0[k] = gross / sd
        out_r[k] = (gross - cost * px) / sd
        out_h[k] = j - e + 1
        k += 1
        i = j + 1
    return out_i[:k], out_r0[:k], out_r[:k], out_h[:k]


def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(h, l, c, n):
    pc = c.shift()
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def on_5m(df):
    # 5-minute bars, stamped at the last 1-minute bar they contain (no lookahead).
    g = df.resample("5min", label="right", closed="right")
    b = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                      "close": g.close.last(), "volume": g.volume.sum()}).dropna()
    b.index = b.index - pd.Timedelta(minutes=1)
    return b


def to_1m(series, idx):
    return series.reindex(idx)


def build(df):
    c, h, l, o, v = df.close, df.high, df.low, df.open, df.volume
    a1 = atr(h, l, c, 14)
    ema200 = c.ewm(span=200, adjust=False).mean()
    r2 = rsi(c, 2)
    r3 = rsi(c, 3)
    b5 = on_5m(df)
    c5 = b5.close
    a5 = atr(b5.high, b5.low, c5, 14)
    mid5 = c5.rolling(20).mean()
    sd5 = c5.rolling(20).std()
    ema50_15 = c.ewm(span=50 * 15, adjust=False).mean()  # ~EMA50 on 15m
    # session VWAP with real volume, UTC day
    day = df.index.floor("D")
    tp = (h + l + c) / 3
    pv = (tp * v).groupby(day).cumsum()
    vv = v.groupby(day).cumsum()
    vwap = pv / vv.replace(0, np.nan)
    dev2 = ((tp - vwap) ** 2 * v).groupby(day).cumsum() / vv.replace(0, np.nan)
    vsd = np.sqrt(dev2)
    bars_in_day = df.groupby(day).cumcount()
    vavg = v.rolling(60).mean()
    hh60 = h.shift(1).rolling(60).max()
    ll60 = l.shift(1).rolling(60).min()

    S = {}

    def add(name, desc, sig, stop, tgt, hold):
        S[name] = (desc, sig.fillna(0).astype(np.int64).values,
                   stop.values.astype(np.float64), tgt.values.astype(np.float64), hold)

    sig = pd.Series(0, index=df.index)
    s = sig.copy(); s[r2 < 5] = 1; s[r2 > 95] = -1
    add("RSI2_FADE_1m", "1m RSI(2)<5 buy / >95 sell; target 1xATR, stop 2xATR, 15 min",
        s, 2 * a1, 1 * a1, 15)

    s = sig.copy(); s[(r2 < 5) & (c > ema200)] = 1; s[(r2 > 95) & (c < ema200)] = -1
    add("RSI2_FADE_TREND_1m", "as above, only with the 1m EMA200 trend", s, 2 * a1, 1 * a1, 15)

    s = sig.copy(); s[(r3 < 20) & (c > ema50_15)] = 1; s[(r3 > 80) & (c < ema50_15)] = -1
    add("PULLBACK_15mTREND", "15m-EMA50 trend, 1m RSI(3) pullback <20/>80; target 1xATR, stop 1.5xATR, 20 min",
        s, 1.5 * a1, 1 * a1, 20)

    up5 = mid5 + 2.5 * sd5; dn5 = mid5 - 2.5 * sd5
    s5 = pd.Series(0, index=c5.index); s5[c5 < dn5] = 1; s5[c5 > up5] = -1
    s = to_1m(s5, df.index)
    dist = to_1m((c5 - mid5).abs(), df.index)
    add("BB_FADE_5m", "5m close outside Bollinger(20,2.5); target middle band, stop 1x that distance, 30 min",
        s, dist, dist, 30)

    s = sig.copy(); ok = bars_in_day >= 60
    s[ok & (c < vwap - 2.5 * vsd)] = 1; s[ok & (c > vwap + 2.5 * vsd)] = -1
    vd = (c - vwap).abs()
    add("VWAP_FADE_REALVOL", "real-volume UTC VWAP, close beyond 2.5 SD; target VWAP, stop 1x that distance, 30 min",
        s, vd, vd, 30)

    body = (c - o)
    spike = (v > 5 * vavg) & (body.abs() > 2 * a1.shift())
    s = sig.copy(); s[spike & (body < 0)] = 1; s[spike & (body > 0)] = -1
    add("VOLUME_SPIKE_FADE", "1m volume >5x avg with candle >2xATR: fade; target half the candle, stop = candle, 15 min",
        s, body.abs(), body.abs() / 2, 15)

    s = sig.copy()
    s[(h > hh60) & (c < hh60)] = -1
    s[(l < ll60) & (c > ll60)] = 1
    mid60 = (hh60 + ll60) / 2
    stop_sw = pd.Series(np.where(s < 0, h - c, c - l), index=df.index) + 0.25 * a1
    add("LIQ_SWEEP_60m", "sweep of prior 60-min high/low that closes back inside: fade; target 60m midpoint, stop past the sweep, 30 min",
        s, stop_sw, (c - mid60).abs(), 30)

    s = sig.copy(); s[r2 < 5] = 1; s[r2 > 95] = -1
    add("RSI2_FADE_1m_WIDE", "1m RSI(2) fade; target 1xATR, stop 3xATR (classic high-win-rate shape), 15 min",
        s, 3 * a1, 1 * a1, 15)

    s5 = pd.Series(0, index=c5.index); r2_5 = rsi(c5, 2)
    s5[r2_5 < 10] = 1; s5[r2_5 > 90] = -1
    a5m = to_1m(a5, df.index)
    add("RSI2_FADE_5m", "5m RSI(2)<10 / >90; target 1x 5m-ATR, stop 2x, 60 min",
        to_1m(s5, df.index), 2 * a5m, 1 * a5m, 60)
    return S


def weekend_block(idx):
    wd = idx.dayofweek; hr = idx.hour
    return ((wd == 4) & (hr >= 21)) | (wd == 5) | (wd == 6) | ((wd == 0) & (hr < 3)) | (hr >= 23)


def stats(r, hold, days):
    n = len(r)
    if n == 0:
        return dict(n=0)
    w = r[r > 0]; ls = r[r <= 0]
    pf = w.sum() / -ls.sum() if ls.sum() < 0 else np.inf
    return dict(n=n, perday=n / max(days, 1), win=100 * len(w) / n, pf=pf, exp=r.mean(),
                aw=w.mean() if len(w) else 0, al=ls.mean() if len(ls) else 0,
                hold=float(np.median(hold)))


def main():
    df = pd.read_csv(DATA, parse_dates=["datetime"], index_col="datetime")
    df = df[~df.index.duplicated()].sort_index()
    print("bars", len(df), df.index[0], df.index[-1], flush=True)
    S = build(df)
    block = weekend_block(df.index)
    op, hi, lo, cl = (df[k].values.astype(np.float64) for k in ("open", "high", "low", "close"))
    is_oos = df.index >= SPLIT
    days_is = df.index[~is_oos].normalize().nunique() * 5 / 7
    days_oos = df.index[is_oos].normalize().nunique() * 5 / 7
    rng = np.random.default_rng(7)
    rows = []
    for name, (desc, sig, sd, td, hold) in S.items():
        sig = sig.copy(); sig[block] = 0
        sd = np.where(sd > 0.0001 * cl, sd, np.nan)  # ignore degenerate stops
        res = {}
        for label, cm in (("0x", 0.0), ("1x", COST), ("1.5x", 1.5 * COST)):
            ii, r0, r, h = simulate(op, hi, lo, cl, sig, sd, td, hold, 2, cm)
            res[label] = (ii, r, h)
        rs = sig.copy(); nz = rs != 0
        rs[nz] = rng.choice(np.array([-1, 1]), nz.sum())
        ii_r, _, rr, hr_ = simulate(op, hi, lo, cl, rs, sd, td, hold, 2, COST)
        for period, mask, days in (("IS", ~is_oos, days_is), ("OOS", is_oos, days_oos)):
            row = dict(name=name, desc=desc, period=period)
            for label, (ii, r, h) in res.items():
                m = mask[ii]
                st = stats(r[m], h[m], days)
                row[label] = st
            m = mask[ii_r]
            row["rand1x"] = stats(rr[m], hr_[m], days)
            rows.append(row)
        print("done", name, flush=True)

    out = ["# Crypto (BTC) short-timeframe scalping scan", "",
           f"Data: Binance BTCUSDT 1-minute, {df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}. "
           f"In-sample before {SPLIT:%Y-%m-%d}, out-of-sample after. Costs 0.04% of price round trip (1.5x = 0.06%). "
           "Entry next bar open; stop live at once; target only after the 2-minute minimum hold; stop assumed first if both hit in one bar. "
           "No entries 23:00-24:00 UTC or Friday 21:00 to Monday 03:00 UTC. One trade at a time per strategy. "
           "Settings fixed in advance; nothing tuned.", "",
           "Your goal: profit factor >= 3 and win rate 65-70%. Acceptance bar from before: PF >= 1.25 at 1.5x costs out-of-sample.", ""]
    for period in ("OOS", "IS"):
        out += [f"## {'Out-of-sample (2024-02-19 on)' if period == 'OOS' else 'In-sample (2017-2024)'}", "",
                "| Strategy | Trades | /day | Win % 0x | PF 0x | Win % 1x | PF 1x | Win % 1.5x | PF 1.5x | Exp R 1.5x | Avg win R | Avg loss R | Median hold min | Random-side PF 1x |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for row in rows:
            if row["period"] != period:
                continue
            a, b, cc, rd = row["0x"], row["1x"], row["1.5x"], row["rand1x"]
            if cc.get("n", 0) == 0:
                out.append(f"| {row['name']} | 0 |"); continue
            out.append(f"| {row['name']} | {cc['n']} | {cc['perday']:.1f} | {a['win']:.1f} | {a['pf']:.2f} | {b['win']:.1f} | {b['pf']:.2f} | "
                       f"{cc['win']:.1f} | {cc['pf']:.2f} | {cc['exp']:+.3f} | {cc['aw']:.2f} | {cc['al']:.2f} | {cc['hold']:.0f} | {rd.get('pf', 0):.2f} |")
        out.append("")
    out += ["## Strategy definitions", ""]
    for name, (desc, *_r) in S.items():
        out.append(f"- **{name}**: {desc}")
    open("reports/crypto_scalp_scan.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
