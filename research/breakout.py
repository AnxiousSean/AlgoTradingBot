"""Previous-day high/low breakout with multi-day hold (candidate strategy "PDB").

Rules (one position per symbol, stop on every trade):
  * Day = GFT day 17:00 -> 17:00 New York.
  * Trend: previous day close vs EMA(n) of daily closes -> long-only or short-only today.
  * Entry: stop order at previous day's high (long) / low (short), live from the
    day start until `end_ny` (New York time). Fill = max(level, bar open).
  * Stop: fill -/+ stop_atr * ATR14(daily), placed immediately (checked on entry bar).
  * Exit: close of the bar ending 16:55 NY on day (entry day + hold_days), or stop.
  * weekend="trade": crypto 24/7.  weekend="flat": no entries on Sat/Sun-labelled days,
    and anything open is closed at Friday 16:55 NY.
Produces trades and per-trade-per-day records (realized R, intraday min R, end-of-day R)
for the prop-firm simulator.
"""
import numpy as np, pandas as pd
import intraday as I


def candidates(M, end_ny, stop_atr, ema):
    d = M["daily"]; D = len(d)
    a = np.ones(D, dtype=int); b = I.ny_slot(M, end_ny)
    up = d["pdc"].to_numpy() > d[ema].to_numpy()
    eL, pL = I.stop_entry(M, d["pdh"].to_numpy(), +1, a, b)
    eS, pS = I.stop_entry(M, d["pdl"].to_numpy(), -1, a, b)
    e = np.where(up, eL, eS); px = np.where(up, pL, pS); side = np.where(up, 1, -1)
    valid = (d["bars"].to_numpy() >= 270) & np.isfinite(d["atr"].to_numpy()) & np.isfinite(d[ema].to_numpy())
    e = np.where(valid, e, -1)
    stop = px - side * stop_atr * d["atr"].to_numpy()
    return e, side, px, stop


def run(M, end_ny=(12, 0), stop_atr=1.0, ema="ema20", hold_days=0, weekend="trade", cost=0.0003):
    e, side, px, stop = candidates(M, end_ny, stop_atr, ema)
    days = M["days"]; D = len(days); NS = I.NSLOT
    dow = days.dayofweek.to_numpy()          # label weekday (Sat=5, Sun=6)
    O, H, L, C = (M[k].reshape(-1) for k in "OHLC")
    xs = M["exit_slot"]
    trades, recs = [], []
    path = np.zeros(D * NS)          # worst equity change vs day start (R), summed over this symbol's trades
    busy_until = -1
    for d in range(D):
        if e[d] < 0:
            continue
        if weekend == "flat" and dow[d] >= 5:
            continue
        g0 = d * NS + e[d]
        if g0 <= busy_until:
            continue
        dx = min(d + hold_days, D - 1)
        if weekend == "flat":
            while dx > d and dow[dx] >= 5:      # never hold into a Sat/Sun-labelled day
                dx -= 1
        g1 = dx * NS + xs[dx]
        s, en, st = side[d], px[d], stop[d]
        risk = abs(en - st)
        if not np.isfinite(risk) or risk <= 0:
            continue
        seg = slice(g0, g1 + 1)
        lo, hi, op, cl = L[seg], H[seg], O[seg], C[seg]
        with np.errstate(invalid="ignore"):
            hit = (lo <= st) if s > 0 else (hi >= st)
        k = np.argmax(hit) if hit.any() else -1
        if k >= 0:
            o = op[k]
            xp = st if k == 0 or np.isnan(o) else (min(st, o) if s > 0 else max(st, o))
            gx, how = g0 + k, "stop"
        else:
            valid = np.where(~np.isnan(cl))[0]
            xp, gx, how = cl[valid[-1]], g0 + valid[-1], "time"
        costR = 2 * cost * en / risk
        R = (s * (xp - en)) / risk - costR
        trades.append(dict(day=days[d], exit_day=days[gx // NS], sym=M.get("sym", ""), side=s,
                           entry=en, stop=st, exit=xp, R=R, how=how, risk_pct=risk / en,
                           entry_slot=int(e[d]), exit_g=int(gx), entry_g=int(g0), days_held=int(gx // NS - d)))
        # per-day records: min open R and end-of-day mark, cost charged on entry day
        for dd in range(d, gx // NS + 1):
            a0 = max(g0, dd * NS); a1 = min(gx, dd * NS + NS - 1)
            l2, h2, c2 = L[a0:a1 + 1], H[a0:a1 + 1], C[a0:a1 + 1]
            worst = np.nanmin(l2) if s > 0 else np.nanmax(h2)
            if dd == gx // NS and how == "stop":
                worst = xp if s > 0 else xp
                worst = min(worst, np.nanmin(l2)) if s > 0 else max(worst, np.nanmax(h2))
            minR = s * (worst - en) / risk - costR
            minR = max(minR, -1.0 - costR) if how == "stop" else minR
            if dd == gx // NS:
                markR = R
            else:
                cc = c2[~np.isnan(c2)]
                markR = s * (cc[-1] - en) / risk - costR
            recs.append(dict(day=days[dd], trade=len(trades) - 1, minR=min(minR, markR), markR=markR,
                             closed=(dd == gx // NS)))
        # per-bar worst contribution for the portfolio intraday low
        n = gx - g0 + 1
        worst_px = (L[g0:gx + 1] if s > 0 else H[g0:gx + 1]).copy()
        close_px = C[g0:gx + 1].copy()
        worst_px = np.where(np.isnan(worst_px), close_px, worst_px)
        if how == "stop":
            worst_px[-1] = xp
            close_px[-1] = xp
        w = s * (worst_px - en) / risk - costR
        m = s * (pd.Series(close_px).ffill().to_numpy() - en) / risk - costR
        if how == "time":
            m[-1] = R
        prevmark = 0.0
        for dd in range(d, gx // NS + 1):
            a0 = max(g0, dd * NS); a1 = min(gx, dd * NS + NS - 1)
            seg_w = w[a0 - g0:a1 - g0 + 1]
            path[a0:a1 + 1] += np.nan_to_num(seg_w - prevmark, nan=0.0)
            if dd == gx // NS:
                path[a1 + 1:dd * NS + NS] += R - prevmark
            prevmark = m[a1 - g0]
        busy_until = gx
    run.path = path.reshape(D, NS)
    return pd.DataFrame(trades), pd.DataFrame(recs)
