# Re-creations of the public TradeLocker Hub bots (tradelocker.com/hub/bots) that
# trade crypto, tested on Binance BTCUSDT 1-minute data 2017-2026. The Hub pages only
# show a short description and a truncated code excerpt, so each rule below is our
# reading of that description, written down before running anything.
#
# Position logic: signal at a bar's close, position taken at the next bar's open,
# held until the rule flips or exits. Costs: 0.04% of price per round trip (1.5x =
# 0.06%), charged as half on each side. Trades on 24/7 data (no weekend rule) so the
# bots are tested the way they were published.
import numpy as np
import pandas as pd

SPLIT = pd.Timestamp("2024-02-19")
COST = 0.0004


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def bars(df, rule):
    g = df.resample(rule, label="right", closed="right")
    return pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                         "close": g.close.last()}).dropna()


def hold_state(enter_long, exit_long, enter_short=None, exit_short=None):
    # Builds a -1/0/+1 position from entry/exit events (evaluated in time order).
    el, xl = enter_long.values, exit_long.values
    es = enter_short.values if enter_short is not None else np.zeros(len(el), bool)
    xs = exit_short.values if exit_short is not None else np.zeros(len(el), bool)
    pos = np.zeros(len(el))
    p = 0
    for i in range(len(el)):
        if p == 1 and xl[i]:
            p = 0
        if p == -1 and xs[i]:
            p = 0
        if p == 0:
            if el[i]:
                p = 1
            elif es[i]:
                p = -1
        pos[i] = p
    return pd.Series(pos, index=enter_long.index)


def strategies(df):
    S = {}
    # 1) Simple is Best (1h): buy RSI<30, sell RSI>70 (stop and reverse)
    b = bars(df, "1h"); r = rsi(b.close)
    S["Simple is Best (RSI 30/70, 1h, reverse)"] = (b, hold_state(r < 30, r > 70, r > 70, r < 30))
    # 2) MACDominator (1h): MACD 12/26/9 crosses, always in the market
    m = b.close.ewm(span=12, adjust=False).mean() - b.close.ewm(span=26, adjust=False).mean()
    sg = m.ewm(span=9, adjust=False).mean()
    S["MACDominator (MACD 12/26/9 cross, 1h)"] = (b, pd.Series(np.where(m > sg, 1.0, -1.0), index=b.index))
    # 3) ScalperBotStrategy (30m): EMA7/EMA14 trend with RSI14 not stretched
    b30 = bars(df, "30min"); e7 = b30.close.ewm(span=7, adjust=False).mean(); e14 = b30.close.ewm(span=14, adjust=False).mean()
    r30 = rsi(b30.close)
    S["ScalperBotStrategy (EMA7/14 + RSI 70/30, 30m)"] = (b30, hold_state((e7 > e14) & (r30 < 70), e7 < e14,
                                                                          (e7 < e14) & (r30 > 30), e7 > e14))
    # 4) RSI Junior (15m): RSI 30/70 reverse
    b15 = bars(df, "15min"); r15 = rsi(b15.close)
    S["RSI Junior (RSI 30/70, 15m, reverse)"] = (b15, hold_state(r15 < 30, r15 > 70, r15 > 70, r15 < 30))
    # 5) RSI Rollercoaster (5m): RSI 30/70 with SMA200 trend (SMA50 gave zero trades), skip when ATR > 1.5x its 100-bar average
    b5 = bars(df, "5min"); r5 = rsi(b5.close); sma = b5.close.rolling(200).mean()
    tr = pd.concat([b5.high - b5.low, (b5.high - b5.close.shift()).abs(), (b5.low - b5.close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean(); calm = atr < 1.5 * atr.rolling(100).mean()
    S["RSI Rollercoaster (RSI + SMA200 + calm filter, 5m)"] = (b5, hold_state((r5 < 30) & (b5.close > sma) & calm, r5 > 50,
                                                                            (r5 > 70) & (b5.close < sma) & calm, r5 < 50))
    # 6) Momentum Maestro (30m): SMA20/SMA50 trend, always in the market
    f, s = b30.close.rolling(20).mean(), b30.close.rolling(50).mean()
    S["Momentum Maestro (SMA20/50, 30m)"] = (b30, pd.Series(np.where(f > s, 1.0, np.where(f < s, -1.0, 0.0)), index=b30.index))
    # 7) Profit Catcher RSI (1m): long below 30, exit above 70
    b1 = df[["open", "high", "low", "close"]]; r1 = rsi(b1.close)
    S["Profit Catcher RSI (long RSI<30 -> >70, 1m)"] = (b1, hold_state(r1 < 30, r1 > 70))
    # 8) Stand-in for FC BTC Adaptive Momentum 4H (rules not public): classic 4h
    #    20-bar breakout trend following, stop and reverse on the opposite 20-bar break
    b4 = bars(df, "4h"); hh = b4.high.shift(1).rolling(20).max(); ll = b4.low.shift(1).rolling(20).min()
    S["4h 20-bar breakout (stand-in for FC BTC 4H)"] = (b4, hold_state(b4.close > hh, b4.close < ll, b4.close < ll, b4.close > hh))
    return S


def evaluate(b, pos, cost):
    pos = pos.shift(1).fillna(0)          # act on the next bar
    ret = b.close.pct_change().fillna(0)  # close-to-close of the held position
    chg = pos.diff().abs().fillna(pos.abs())
    pnl = pos * ret - chg * cost / 2
    # trades = runs of constant non-zero position
    tid = (pos != pos.shift()).cumsum()
    t = pd.DataFrame({"pnl": pnl, "pos": pos, "tid": tid, "ts": pnl.index})
    t = t[t.pos != 0].groupby("tid").agg(pnl=("pnl", "sum"), start=("ts", "first"), bars=("pnl", "size"))
    return pnl, t


def summarize(pnl, t, lev=0.6):
    if len(t) == 0:
        return dict(n=0)
    w, l = t.pnl[t.pnl > 0], t.pnl[t.pnl <= 0]
    eq = (pnl * lev).cumsum()
    dd = (eq.cummax() - eq).max()
    daily = (pnl * lev).groupby(pnl.index.normalize()).sum()
    days = max(1, (pnl.index[-1] - pnl.index[0]).days)
    return dict(n=len(t), perday=len(t) / days, win=100 * len(w) / len(t),
                pf=w.sum() / -l.sum() if l.sum() < 0 else np.inf, net=100 * eq.iloc[-1], dd=100 * dd,
                worst=-100 * daily.min(), yearly=100 * eq.iloc[-1] / days * 365)


def main():
    df = pd.read_csv("data/BTC_1m.csv", parse_dates=["datetime"], index_col="datetime")
    df = df[~df.index.duplicated()].sort_index()
    S = strategies(df)
    rows = []
    for name, (b, pos) in S.items():
        for per, lo, hi in (("OOS", SPLIT, None), ("IS", None, SPLIT)):
            res = {}
            for lab, c in (("0x", 0.0), ("1x", COST), ("1.5x", 1.5 * COST)):
                pnl, t = evaluate(b, pos, c)
                m = (pnl.index >= lo) if lo is not None else (pnl.index < hi)
                tm = (t.start >= lo) if lo is not None else (t.start < hi)
                res[lab] = summarize(pnl[m], t[tm])
            rows.append((name, per, res))
        print("done", name, flush=True)
    L = ["# TradeLocker Hub crypto bots, re-created and tested on BTC", "",
         "Source: the public bot list on tradelocker.com/hub/bots (16 bots, 9 tested on crypto). Rules are our reading of each page's "
         "description and code excerpt; they may differ from the authors' full code. Binance BTCUSDT 1-minute data "
         f"{df.index[0]:%Y-%m-%d} to {df.index[-1]:%Y-%m-%d}; in-sample before {SPLIT:%Y-%m-%d}, out-of-sample after. "
         "Costs 0.04% round trip (1.5x = 0.06%). Money columns assume about $3,000 of BTC on a $5,000 account "
         "(0.6x, the most a 1:2 crypto account allows under a 30% margin cap). Traded 24/7.", ""]
    for per, title in (("OOS", "Out-of-sample (2024-02-19 on)"), ("IS", "In-sample (2017-2024)")):
        L += [f"## {title}", "",
              "| Bot (our re-creation) | Trades | Trades/day | Win % 1x | PF 0x | PF 1x | PF 1.5x | Net % 1.5x | Per year % 1.5x | Max DD % 1.5x | Worst day % 1.5x |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for name, p, res in rows:
            if p != per:
                continue
            a, b1, c = res["0x"], res["1x"], res["1.5x"]
            if c.get("n", 0) == 0:
                L.append(f"| {name} | 0 |"); continue
            L.append(f"| {name} | {c['n']} | {c['perday']:.2f} | {b1['win']:.1f} | {a['pf']:.2f} | {b1['pf']:.2f} | {c['pf']:.2f} | "
                     f"{c['net']:.1f} | {c['yearly']:.1f} | {c['dd']:.1f} | {c['worst']:.2f} |")
        L.append("")
    open("reports/hub_bots_btc.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
