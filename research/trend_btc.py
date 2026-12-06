# BTC trend following on longer timeframes, for a FUNDED $25,000 GFT account.
#
# All candidate systems are classic published / textbook rules, written down before
# running anything:
#   DON4H_20_10   4-hour Donchian: enter on a close beyond the 20-bar high/low, exit on the 10-bar opposite
#   DON4H_55_20   4-hour Donchian 55/20 (Turtle "system 2" lengths)
#   DOND_20_10    daily Donchian 20/10
#   EMA4H_20_100  4-hour EMA20/EMA100: long above, short below
#   TSMOM_D_28    daily time-series momentum: sign of the 28-day return (Liu & Tsyvinski 2021 use 1-4 weeks)
#   SMAD_100      daily close vs SMA100: long above, short below
# Each also runs LONG-ONLY (BTC has drifted up; long-only mostly measures that drift).
#
# Every trade gets an initial stop 2 x ATR(20) of its own timeframe from the entry
# (1R). Size = $125 risk (0.5% of $25,000) / stop distance, capped so the position
# is at most $15,000 of BTC (30% margin at 1:2). Stops are checked on 1-hour bars.
# A stopped-out trade is not re-entered until the system gives a fresh signal.
# Costs: 0.04% of price round trip (1.5x = 0.06%) + an overnight fee per day held
# (assumed 0.05% of position value per day; 0 and 0.10% shown for sensitivity).
#
# In-sample before 2024-02-19, out-of-sample after. Settings chosen on in-sample;
# robustness = lookbacks +-20%.
import numpy as np
import pandas as pd
from numba import njit

SPLIT = pd.Timestamp("2024-02-19")
ACCOUNT = 25000.0
RISK = 125.0
MAX_NOTIONAL = 15000.0
COST = 0.0004
SWAP = 0.0005


def load():
    df = pd.read_csv("data/BTC_1m.csv", parse_dates=["datetime"], index_col="datetime")
    df = df[~df.index.duplicated()].sort_index()
    return df


def bars(df, rule):
    g = df.resample(rule, label="right", closed="right")
    return pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                         "close": g.close.last()}).dropna()


def atr(b, n=20):
    c = b.close
    tr = pd.concat([b.high - b.low, (b.high - c.shift()).abs(), (b.low - c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def state(el, xl, es, xs):
    p, out = 0, np.zeros(len(el))
    for i in range(len(el)):
        if p == 1 and (xl[i] or es[i]):
            p = 0
        if p == -1 and (xs[i] or el[i]):
            p = 0
        if p == 0:
            p = 1 if el[i] else (-1 if es[i] else 0)
        out[i] = p
    return out


def systems(df, scale=1.0):
    h4, d1 = bars(df, "4h"), bars(df, "1D")
    S = {}

    def don(b, n, m):
        n, m = max(2, int(round(n * scale))), max(2, int(round(m * scale)))
        hh, ll = b.high.shift(1).rolling(n).max(), b.low.shift(1).rolling(n).min()
        xh, xl = b.high.shift(1).rolling(m).max(), b.low.shift(1).rolling(m).min()
        c = b.close
        return state((c > hh).values, (c < xl).values, (c < ll).values, (c > xh).values)

    S["DON4H_20_10"] = (h4, don(h4, 20, 10))
    S["DON4H_55_20"] = (h4, don(h4, 55, 20))
    S["DOND_20_10"] = (d1, don(d1, 20, 10))
    f, s = h4.close.ewm(span=int(20 * scale)).mean(), h4.close.ewm(span=int(100 * scale)).mean()
    S["EMA4H_20_100"] = (h4, np.where(f > s, 1.0, -1.0))
    k = int(round(28 * scale))
    S["TSMOM_D_28"] = (d1, np.sign(d1.close / d1.close.shift(k) - 1).fillna(0).values)
    S["SMAD_100"] = (d1, np.where(d1.close > d1.close.rolling(int(100 * scale)).mean(), 1.0, -1.0))
    out = {}
    for name, (b, want) in S.items():
        out[name] = (b, np.asarray(want, float), atr(b).values)
        out[name + "_LONG"] = (b, np.maximum(np.asarray(want, float), 0), atr(b).values)
    return out


@njit(cache=True)
def simulate(h_open, h_high, h_low, h_close, want_h, atr_h, newsig_h, cost, swap_per_hour, risk, max_notional):
    # want_h / atr_h / newsig_h are the higher-timeframe values known at each 1h bar's open.
    n = len(h_close)
    pos = 0.0          # BTC units (signed)
    entry = 0.0
    stop = 0.0
    blocked = 0        # direction blocked after a stop until a fresh signal
    side = 0
    mtm = np.zeros(n)  # $ P&L per hour bar (mark to market)
    tr_pnl = np.zeros(n)
    tr_start = np.zeros(n, np.int64)
    tr_r = np.zeros(n)
    k = 0
    prev_close = h_open[0]
    for i in range(n):
        w = int(want_h[i])
        if newsig_h[i]:
            blocked = 0
        # exit / flip at this bar's open if the wanted side changed
        if side != 0 and w != side:
            px = h_open[i]
            pnl = pos * (px - prev_close) - abs(pos) * px * cost / 2
            mtm[i] += pnl
            tr_pnl[k] += pnl
            tr_r[k] = tr_pnl[k] / risk
            k += 1
            pos = 0.0; side = 0
            prev_close = px
        # entry at this bar's open
        if side == 0 and w != 0 and w != blocked and atr_h[i] > 0:
            px = h_open[i]
            sd = 2.0 * atr_h[i]
            units = min(risk / sd, max_notional / px)
            side = w; pos = side * units; entry = px; stop = px - side * sd
            mtm[i] -= units * px * cost / 2
            tr_pnl[k] = -units * px * cost / 2
            tr_start[k] = i
            prev_close = px
        if side != 0:
            hit = (side > 0 and h_low[i] <= stop) or (side < 0 and h_high[i] >= stop)
            if hit:
                px = stop
                if side > 0 and h_open[i] < stop:
                    px = h_open[i]
                if side < 0 and h_open[i] > stop:
                    px = h_open[i]
                pnl = pos * (px - prev_close) - abs(pos) * px * cost / 2
                mtm[i] += pnl
                tr_pnl[k] += pnl
                tr_r[k] = tr_pnl[k] / risk
                k += 1
                blocked = side
                pos = 0.0; side = 0
                prev_close = h_close[i]
                continue
            pnl = pos * (h_close[i] - prev_close) - abs(pos) * h_close[i] * swap_per_hour
            mtm[i] += pnl
            tr_pnl[k] += pnl
            prev_close = h_close[i]
            # a winning position grows; trim it back to the cap once it is 50% over,
            # so margin stays under the limit and one coin cannot dominate a day
            if abs(pos) * h_close[i] > 1.5 * max_notional:
                new_units = max_notional / h_close[i]
                trim = abs(pos) - new_units
                c = trim * h_close[i] * cost / 2
                mtm[i] -= c
                tr_pnl[k] -= c
                pos = side * new_units
        else:
            prev_close = h_close[i]
    return mtm, tr_start[:k], tr_pnl[:k], tr_r[:k]


def run(h1, b, want, a, cost, swap):
    # map higher-timeframe values onto 1h bars: a value computed at the close of an
    # HTF bar is used from the next 1h bar on (index = bar close time, so ffill is safe)
    w = pd.Series(want, index=b.index).reindex(h1.index, method="ffill").shift(1).fillna(0).values
    at = pd.Series(a, index=b.index).reindex(h1.index, method="ffill").shift(1).fillna(0).values
    ws = pd.Series(want, index=b.index)
    new = (ws != ws.shift()).reindex(h1.index).fillna(False).shift(1).fillna(False).values.astype(np.bool_)
    mtm, st, pnl, r = simulate(h1.open.values, h1.high.values, h1.low.values, h1.close.values, w, at, new,
                               cost, swap / 24.0, RISK, MAX_NOTIONAL)
    daily = pd.Series(mtm, index=h1.index).groupby(h1.index.normalize()).sum()
    trades = pd.DataFrame({"t": h1.index[st], "pnl": pnl, "R": r})
    return daily, trades


def metrics(daily, trades):
    if len(trades) == 0:
        return dict(n=0)
    w, l = trades.pnl[trades.pnl > 0].sum(), -trades.pnl[trades.pnl <= 0].sum()
    eq = daily.cumsum()
    dd = (eq.cummax().clip(lower=0) - eq).max()
    years = max(0.1, (daily.index[-1] - daily.index[0]).days / 365.25)
    return dict(n=len(trades), win=100 * (trades.pnl > 0).mean(), pf=w / l if l > 0 else np.inf,
                exp=trades.R.mean(), net=100 * eq.iloc[-1] / ACCOUNT, yr=100 * eq.iloc[-1] / ACCOUNT / years,
                dd=100 * dd / ACCOUNT, worst=-100 * daily.min() / ACCOUNT, perwk=len(trades) / years / 52)


def mc_year(daily, runs=5000, days=365, seed=1):
    # Resample 5-day blocks of daily P&L (keeps some of the multi-day trade structure)
    # for one year: breach = -4% day vs day start or equity <= -10% static; bot stop -7%.
    v = daily.values
    rng = np.random.default_rng(seed)
    br = st = 0
    ends = []
    for _ in range(runs):
        eq = 0.0
        out = None
        for _b in range(days // 5):
            s = rng.integers(0, len(v) - 5)
            for x in v[s:s + 5]:
                if x <= -0.04 * ACCOUNT or eq + x <= -0.10 * ACCOUNT:
                    out = "B"; break
                eq += x
                if eq <= -0.07 * ACCOUNT:
                    out = "S"; break
            if out:
                break
        if out == "B":
            br += 1
        elif out == "S":
            st += 1
        ends.append(eq)
    e = np.array(ends) / ACCOUNT * 100
    return 100 * br / runs, 100 * st / runs, np.median(e), np.percentile(e, 10), 100 * (e > 0).mean()


def main():
    df = load()
    h1 = bars(df, "1h")
    base = systems(df)
    rows = []
    L = ["# BTC trend following on longer timeframes (funded $25,000 account)", "",
         f"Binance BTCUSDT {df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}, 24/7 including weekends. In-sample before "
         f"{SPLIT:%Y-%m-%d}, out-of-sample after. Risk $125 (0.5%) per trade with a 2 x ATR(20) initial stop, position capped "
         "at $15,000 of BTC (30% margin at 1:2). Costs 0.04% round trip (1.5x = 0.06%) plus an overnight fee of 0.05% of "
         "position value per day (assumed - check the real BTCUSD swap in TradeLocker). Stops checked on 1-hour bars.", "",
         "Systems fixed in advance (classic rules); _LONG = long-only version.", ""]
    res = {}
    for name, (b, want, a) in base.items():
        for lab, c, sw in (("1.5x", 1.5 * COST, SWAP), ("1x", COST, SWAP), ("1.5x noswap", 1.5 * COST, 0.0),
                           ("1.5x swap0.10", 1.5 * COST, 2 * SWAP), ("0x", 0.0, 0.0)):
            res[(name, lab)] = run(h1, b, want, a, c, sw)
        print("done", name, flush=True)
    hdr = ("| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |")
    sep = "|---|" + "---:|" * 12
    for per, title, sel in (("OOS", "Out-of-sample (2024-02-19 on)", lambda x: x >= SPLIT),
                            ("IS", "In-sample (2017-2024)", lambda x: x < SPLIT)):
        L += [f"## {title}", "", hdr, sep]
        for name in base:
            out = {}
            for lab in ("1.5x", "1x", "1.5x noswap", "1.5x swap0.10"):
                d, t = res[(name, lab)]
                out[lab] = metrics(d[sel(d.index)], t[sel(t.t)])
            m = out["1.5x"]
            if m["n"] == 0:
                L.append(f"| {name} | 0 |"); continue
            L.append(f"| {name} | {m['n']} | {m['perwk']:.1f} | {m['win']:.1f} | {m['exp']:+.2f} | {m['pf']:.2f} | "
                     f"{out['1x']['pf']:.2f} | {out['1.5x noswap']['pf']:.2f} | {out['1.5x swap0.10']['pf']:.2f} | "
                     f"{m['net']:.1f} | {m['yr']:.1f} | {m['dd']:.1f} | {m['worst']:.2f} |")
            rows.append((per, name, m))
        L.append("")
    # choose on in-sample: best PF at 1.5x among both-direction AND long-only systems with >= 100 IS trades
    is_rows = [(n, m) for p, n, m in rows if p == "IS" and m["n"] >= 100]
    best = max(is_rows, key=lambda x: x[1]["pf"])[0]
    L += ["## Choice (in-sample only)", "",
          f"Highest in-sample PF at 1.5x costs with at least 100 trades: **{best}**.", ""]
    # robustness of the chosen system: lookbacks +-20% (in-sample and out-of-sample)
    L += ["## Robustness of the chosen system: all lookbacks x0.8 / x1.2", "",
          "| Lookbacks | IS PF | OOS PF | OOS trades |", "|---|---:|---:|---:|"]
    for sc in (0.8, 1.0, 1.2):
        b, want, a = systems(df, sc)[best]
        d, t = run(h1, b, want, a, 1.5 * COST, SWAP)
        mi = metrics(d[d.index < SPLIT], t[t.t < SPLIT]); mo = metrics(d[d.index >= SPLIT], t[t.t >= SPLIT])
        L.append(f"| x{sc} | {mi['pf']:.2f} | {mo['pf']:.2f} | {mo['n']} |")
    # random direction benchmark for the chosen system: random side at the same entry moments
    b, want, a = base[best]
    rng = np.random.default_rng(3)
    ws = pd.Series(want)
    flips = (ws != ws.shift()).cumsum()
    rnd_side = flips.map(dict(zip(flips.unique(), rng.choice([-1, 1], flips.nunique())))).values
    rwant = np.where(want != 0, np.abs(want) * rnd_side, 0)
    d_r, t_r = run(h1, b, rwant, a, COST, SWAP)
    d_1, t_1 = res[(best, "1x")]
    L += ["", "## Real vs random direction (chosen system, 1x costs, same entry and exit moments)", ""]
    for per, sel in (("In-sample", lambda x: x < SPLIT), ("Out-of-sample", lambda x: x >= SPLIT)):
        L.append(f"- {per}: real PF {metrics(d_1[sel(d_1.index)], t_1[sel(t_1.t)])['pf']:.2f} vs random PF "
                 f"{metrics(d_r[sel(d_r.index)], t_r[sel(t_r.t)])['pf']:.2f}")
    # buy and hold reference
    oos_d = h1.close[h1.index >= SPLIT]
    L += ["", f"Reference: BTC itself moved {100 * (oos_d.iloc[-1] / oos_d.iloc[0] - 1):+.0f}% over the out-of-sample period.", ""]
    # year by year + Monte Carlo for the chosen system
    d, t = res[(best, "1.5x")]
    L += ["## Year by year (chosen system, 1.5x costs + 0.05%/day fee)", "", "| Year | Trades | PF | Net % of $25k |", "|---|---:|---:|---:|"]
    for y in sorted(set(t.t.dt.year)):
        ty = t[t.t.dt.year == y]; dy = d[d.index.year == y]
        w, l = ty.pnl[ty.pnl > 0].sum(), -ty.pnl[ty.pnl <= 0].sum()
        L.append(f"| {y} | {len(ty)} | {w / l if l > 0 else float('inf'):.2f} | {100 * dy.sum() / ACCOUNT:+.1f} |")
    od = d[d.index >= SPLIT]
    br, st, med, p10, pos = mc_year(od)
    m = metrics(od, t[t.t >= SPLIT])
    L += ["", "## One year on the funded account (Monte Carlo from out-of-sample days, 5000 runs)", "",
          f"- firm limit broken: {br:.1f}%; bot's own -7% stop: {st:.1f}%",
          f"- return after one year: median {med:+.1f}%, bad case (10th pct) {p10:+.1f}%, profitable in {pos:.0f}% of runs", "",
          "## Acceptance (out-of-sample, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, breach < 15%)", ""]
    fails = []
    if m["n"] < 100: fails.append(f"trades {m['n']} < 100")
    if m["pf"] < 1.25: fails.append(f"PF {m['pf']:.2f} < 1.25")
    if m["dd"] > 6: fails.append(f"max DD {m['dd']:.1f}% > 6%")
    if m["worst"] > 2.5: fails.append(f"worst day {m['worst']:.2f}% > 2.5%")
    if br >= 15: fails.append(f"breach {br:.1f}% >= 15%")
    L.append(f"- {best}: **{'READY' if not fails else 'NOT READY: ' + '; '.join(fails)}**")
    open("reports/trend_btc_report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
