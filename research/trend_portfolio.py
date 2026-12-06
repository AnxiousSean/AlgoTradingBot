# Multi-coin trend-following portfolio for the funded $25,000 account.
#
# Same six classic systems as trend_btc.py (plus long-only versions), run on 12
# large coins at once; each coin trades independently, results are added up.
#   Coins: BTC ETH SOL XRP LTC BNB ADA DOGE LINK BCH DOT AVAX (Binance spot, 1h bars).
#   NOTE: these are coins that are big TODAY (survivorship bias: coins that died are
#   missing), which flatters long-only results. Each coin starts when Binance listed it.
#   Risk per trade: $62.50 (0.25% of $25,000) with a 2 x ATR(20) initial stop; each
#   position capped at $1,250 of coin, so 12 open positions use at most $15,000
#   (30% margin at 1:2) and all 12 stopped at once lose about 3%.
#   Costs: BTC/ETH 0.04% round trip, other coins 0.08% (CFD spreads on alts are wider),
#   1.5x for acceptance; overnight fee 0.05% of position value per day (assumed).
# Choice on in-sample portfolio PF (before 2024-02-19) only; out-of-sample once.
import numpy as np
import pandas as pd

import trend_btc as T

COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "LTCUSDT", "BNBUSDT", "ADAUSDT", "DOGEUSDT",
         "LINKUSDT", "BCHUSDT", "DOTUSDT", "AVAXUSDT"]
T.RISK = 62.5
T.MAX_NOTIONAL = 1250.0
SPLIT = T.SPLIT
ACCOUNT = T.ACCOUNT


def load(sym):
    df = pd.read_csv("data/coins/%s_1h.csv" % sym, parse_dates=["datetime"], index_col="datetime")
    return df[~df.index.duplicated()].sort_index()


def cost_of(sym):
    return 0.0004 if sym in ("BTCUSDT", "ETHUSDT") else 0.0008


def portfolio(data, name, cmult, swap, scale=1.0, rand_seed=None):
    days, trades = [], []
    for sym, h1 in data.items():
        b, want, a = T.systems(h1, scale)[name]
        if rand_seed is not None:
            rng = np.random.default_rng(rand_seed + hash(sym) % 1000)
            ws = pd.Series(want)
            seg = (ws != ws.shift()).cumsum()
            side = seg.map(dict(zip(seg.unique(), rng.choice([-1, 1], seg.nunique())))).values
            want = np.where(want != 0, np.abs(want) * side, 0)
        d, t = T.run(h1, b, want, a, cmult * cost_of(sym), swap)
        t["coin"] = sym
        days.append(d)
        trades.append(t)
    daily = pd.concat(days, axis=1).fillna(0).sum(axis=1).sort_index()
    return daily, pd.concat(trades, ignore_index=True)


def main():
    data = {s: load(s) for s in COINS}
    names = list(T.systems(data["BTCUSDT"]).keys())
    res = {}
    for n in names:
        for lab, cm, sw in (("1.5x", 1.5, T.SWAP), ("1x", 1.0, T.SWAP), ("nofee", 1.5, 0.0), ("fee10", 1.5, 2 * T.SWAP)):
            res[(n, lab)] = portfolio(data, n, cm, sw)
        print("done", n, flush=True)
    L = ["# Multi-coin trend-following portfolio (funded $25,000 account)", "",
         "12 coins (BTC ETH SOL XRP LTC BNB ADA DOGE LINK BCH DOT AVAX), Binance spot 1-hour data to 2026-10-31, 24/7. "
         f"In-sample before {SPLIT:%Y-%m-%d}, out-of-sample after. $62.50 risk per trade (0.25%), 2 x ATR(20) initial stop, "
         "max $1,250 per coin (12 positions = $15,000 = 30% margin at 1:2). Costs: BTC/ETH 0.04%, others 0.08% round trip, "
         "1.5x in the main columns; overnight fee 0.05%/day of position value (assumed). "
         "Caution: today's big coins only (survivorship bias), which flatters long-only systems.", ""]
    hdr = "| System | Trades | Per week | Win % | Avg R | PF 1.5x | PF 1x | PF no fee | PF fee 0.10% | Net % | Per year % | Max DD % | Worst day % |"
    rows = {}
    for per, title, sel in (("OOS", "Out-of-sample (2024-02-19 to 2026-10)", lambda x: x >= SPLIT),
                            ("IS", "In-sample (2017-2024)", lambda x: x < SPLIT)):
        L += [f"## {title}", "", hdr, "|---|" + "---:|" * 12]
        for n in names:
            out = {lab: T.metrics(res[(n, lab)][0][sel(res[(n, lab)][0].index)], res[(n, lab)][1][sel(res[(n, lab)][1].t)])
                   for lab in ("1.5x", "1x", "nofee", "fee10")}
            m = out["1.5x"]
            rows[(per, n)] = m
            L.append(f"| {n} | {m['n']} | {m['perwk']:.1f} | {m['win']:.1f} | {m['exp']:+.2f} | {m['pf']:.2f} | {out['1x']['pf']:.2f} | "
                     f"{out['nofee']['pf']:.2f} | {out['fee10']['pf']:.2f} | {m['net']:.1f} | {m['yr']:.1f} | {m['dd']:.1f} | {m['worst']:.2f} |")
        L.append("")
    best = max([n for n in names if rows[("IS", n)]["n"] >= 100], key=lambda n: rows[("IS", n)]["pf"])
    L += ["## Choice (in-sample only)", "", f"Highest in-sample portfolio PF at 1.5x: **{best}**.", "",
          "## Robustness: lookbacks x0.8 / x1.2", "", "| Lookbacks | IS PF | OOS PF | OOS trades |", "|---|---:|---:|---:|"]
    for sc in (0.8, 1.0, 1.2):
        d, t = portfolio(data, best, 1.5, T.SWAP, sc)
        mi = T.metrics(d[d.index < SPLIT], t[t.t < SPLIT]); mo = T.metrics(d[d.index >= SPLIT], t[t.t >= SPLIT])
        L.append(f"| x{sc} | {mi['pf']:.2f} | {mo['pf']:.2f} | {mo['n']} |")
    L += ["", "## Real vs random direction (chosen system, 1x costs; random = coin flip per signal, 3 seeds)", ""]
    d1, t1 = res[(best, "1x")]
    rnd = [portfolio(data, best, 1.0, T.SWAP, rand_seed=s) for s in (1, 2, 3)]
    for per, sel in (("In-sample", lambda x: x < SPLIT), ("Out-of-sample", lambda x: x >= SPLIT)):
        rp = [T.metrics(dr[sel(dr.index)], tr[sel(tr.t)])["pf"] for dr, tr in rnd]
        L.append(f"- {per}: real PF {T.metrics(d1[sel(d1.index)], t1[sel(t1.t)])['pf']:.2f} vs random "
                 + ", ".join(f"{x:.2f}" for x in rp))
    d, t = res[(best, "1.5x")]
    L += ["", "## Year by year (chosen system, 1.5x costs + fee)", "", "| Year | Trades | PF | Net % of $25k |", "|---|---:|---:|---:|"]
    for y in sorted(set(t.t.dt.year)):
        ty, dy = t[t.t.dt.year == y], d[d.index.year == y]
        w, l = ty.pnl[ty.pnl > 0].sum(), -ty.pnl[ty.pnl <= 0].sum()
        L.append(f"| {y} | {len(ty)} | {w / l if l > 0 else float('inf'):.2f} | {100 * dy.sum() / ACCOUNT:+.1f} |")
    L += ["", "## Per coin, out-of-sample (chosen system, 1.5x)", "", "| Coin | Trades | PF | Net $ |", "|---|---:|---:|---:|"]
    to = t[t.t >= SPLIT]
    for c, g in to.groupby("coin"):
        w, l = g.pnl[g.pnl > 0].sum(), -g.pnl[g.pnl <= 0].sum()
        L.append(f"| {c} | {len(g)} | {w / l if l > 0 else float('inf'):.2f} | {g.pnl.sum():+.0f} |")
    od = d[d.index >= SPLIT]
    br, st, med, p10, pos = T.mc_year(od)
    m = T.metrics(od, to)
    L += ["", "## One year on the funded account (Monte Carlo, 5-day blocks of out-of-sample days, 5000 runs)", "",
          f"- firm limit broken: {br:.1f}%; bot's own -7% stop: {st:.1f}%",
          f"- return after one year: median {med:+.1f}%, bad case (10th pct) {p10:+.1f}%, profitable in {pos:.0f}% of runs", "",
          "## Acceptance (out-of-sample, 1.5x: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, breach < 15%)", ""]
    fails = []
    if m["n"] < 100: fails.append(f"trades {m['n']} < 100")
    if m["pf"] < 1.25: fails.append(f"PF {m['pf']:.2f} < 1.25")
    if m["dd"] > 6: fails.append(f"max DD {m['dd']:.1f}% > 6%")
    if m["worst"] > 2.5: fails.append(f"worst day {m['worst']:.2f}% > 2.5%")
    if br >= 15: fails.append(f"breach {br:.1f}% >= 15%")
    L.append(f"- {best}: **{'READY' if not fails else 'NOT READY: ' + '; '.join(fails)}**")
    open("reports/trend_portfolio_report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
