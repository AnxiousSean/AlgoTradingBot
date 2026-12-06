"""Intraday strategy families. Each returns a trades DataFrame from intraday.simulate.
All: one trade per symbol per day max, stop on every trade, flat by 16:55 New York.
<= 4 tunable parameters each.
"""
import numpy as np
import intraday as I

SESSIONS = {  # (clock, hh, mm)
    "gft17": ("ny", 17, 0), "asia00": ("utc", 0, 0), "lon08": ("ny", 3, 0), "ny0930": ("ny", 9, 30),
}


def _slot(M, spec):
    clk, h, m = spec
    return I.ny_slot(M, (h, m)) if clk == "ny" else I.utc_slot(M, (h, m))


def _valid(M):
    return (M["daily"]["bars"].to_numpy() >= 270) & np.isfinite(M["daily"]["atr"].to_numpy())


def _merge_two_sides(eL, pL, eS, pS):
    """take whichever side triggers first"""
    useL = (eL >= 0) & ((eS < 0) | (eL <= eS))
    useS = (eS >= 0) & ~useL
    e = np.where(useL, eL, np.where(useS, eS, -1))
    side = np.where(useL, 1, -1)
    px = np.where(useL, pL, pS)
    return e, side, px


def _trend(M, kind):
    d = M["daily"]
    if kind == "none":
        return np.ones(len(d)), np.ones(len(d))
    ema = d[kind].to_numpy()
    up = d["pdc"].to_numpy() > ema
    return up.astype(float), (~up).astype(float)


# F1 ------------------------------------------------------------------------
def orb(M, session, range_min, stop_mode, trend, cost):
    """Opening-range breakout from a session open, hold to EOD."""
    s0 = _slot(M, SESSIONS[session])
    nb = range_min // 5
    D = len(s0)
    cols = np.arange(I.NSLOT)[None, :]
    rmask = (cols >= s0[:, None]) & (cols < (s0 + nb)[:, None])
    with np.errstate(all="ignore"):
        rh = np.nanmax(np.where(rmask, M["H"], np.nan), axis=1)
        rl = np.nanmin(np.where(rmask, M["L"], np.nan), axis=1)
    a, b = s0 + nb, np.minimum(s0 + nb + 48, M["exit_slot"] - 1)       # 4h entry window
    eL, pL = I.stop_entry(M, rh, +1, a, b)
    eS, pS = I.stop_entry(M, rl, -1, a, b)
    upok, dnok = _trend(M, trend)
    eL = np.where(upok > 0, eL, -1); eS = np.where(dnok > 0, eS, -1)
    e, side, px = _merge_two_sides(eL, pL, eS, pS)
    stop = np.where(side > 0, rl, rh) if stop_mode == "opp" else (rh + rl) / 2
    e = np.where(_valid(M) & (s0 >= 0), e, -1)
    return I.simulate(M, e, side, px, stop, np.full(D, np.nan), cost)


# F2 ------------------------------------------------------------------------
def momentum(M, t_ny, thresh_atr, stop_atr, cost):
    """Intraday time-series momentum: sign of (price at T - day open) -> hold to EOD."""
    s = I.ny_slot(M, t_ny) - 1                      # bar closing at T
    D = len(s); ar = np.arange(D)
    c = M["C"][ar, s]
    d = M["daily"]; atr = d["atr"].to_numpy(); op = d["open"].to_numpy()
    r = c - op
    side = np.sign(r).astype(int)
    sig = np.abs(r) > thresh_atr * atr
    e, px = I.market_after(M, np.where(sig & _valid(M) & (side != 0), s, -1))
    stop = px - side * stop_atr * atr
    return I.simulate(M, e, side, px, stop, np.full(D, np.nan), cost)


# F3 ------------------------------------------------------------------------
def pdhl_breakout(M, end_ny, stop_atr, trend, cost):
    """Break of previous GFT-day high/low, stop k*ATR, hold to EOD."""
    d = M["daily"]; D = len(d)
    a = np.full(D, 1); b = I.ny_slot(M, end_ny)
    eL, pL = I.stop_entry(M, d["pdh"].to_numpy(), +1, a, b)
    eS, pS = I.stop_entry(M, d["pdl"].to_numpy(), -1, a, b)
    upok, dnok = _trend(M, trend)
    eL = np.where(upok > 0, eL, -1); eS = np.where(dnok > 0, eS, -1)
    e, side, px = _merge_two_sides(eL, pL, eS, pS)
    stop = px - side * stop_atr * d["atr"].to_numpy()
    e = np.where(_valid(M), e, -1)
    return I.simulate(M, e, side, px, stop, np.full(D, np.nan), cost)


# F4 ------------------------------------------------------------------------
def fade(M, k_atr, deadline_ny, target_mode, stop_atr, cost):
    """Fade an extension of k*ATR from the day open; target back toward the open."""
    d = M["daily"]; D = len(d)
    op, atr = d["open"].to_numpy(), d["atr"].to_numpy()
    dl = I.ny_slot(M, deadline_ny)
    cols = np.arange(I.NSLOT)[None, :]
    win = (cols >= 1) & (cols < dl[:, None])
    with np.errstate(invalid="ignore"):
        upx = win & (M["C"] >= (op + k_atr * atr)[:, None])
        dnx = win & (M["C"] <= (op - k_atr * atr)[:, None])
    su, sd = I.first_true(upx), I.first_true(dnx)
    useS = (su >= 0) & ((sd < 0) | (su <= sd))           # up-extension -> short
    useL = (sd >= 0) & ~useS
    sig = np.where(useS, su, np.where(useL, sd, -1))
    side = np.where(useS, -1, 1)
    e, px = I.market_after(M, np.where(_valid(M), sig, -1))
    stop = px - side * stop_atr * atr
    tgt = op if target_mode == "open" else (px + op) / 2
    return I.simulate(M, e, side, px, stop, tgt, cost)


# F5 ------------------------------------------------------------------------
def _rsi(close, n):
    import pandas as pd
    dlt = pd.Series(close).diff()
    up = dlt.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-dlt.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn)).to_numpy()


def pullback(M, ema, rsi_n, rsi_thr, stop_atr, cost, close_series=None):
    """Daily trend filter + 5m RSI pullback, enter with trend, hold to EOD."""
    d = M["daily"]; D = len(d)
    rsi = I.to_matrix(M, _rsi(close_series, rsi_n))
    up = d["pdc"].to_numpy() > d[ema].to_numpy()
    a, b = I.ny_slot(M, (3, 0)), I.ny_slot(M, (14, 0))
    cols = np.arange(I.NSLOT)[None, :]
    win = (cols >= a[:, None]) & (cols < b[:, None])
    with np.errstate(invalid="ignore"):
        cond = np.where(up[:, None], rsi < rsi_thr, rsi > 100 - rsi_thr) & win
    sig = I.first_true(cond)
    side = np.where(up, 1, -1)
    e, px = I.market_after(M, np.where(_valid(M), sig, -1))
    stop = px - side * stop_atr * d["atr"].to_numpy()
    return I.simulate(M, e, side, px, stop, np.full(D, np.nan), cost)


# F6 (data-mining control) ---------------------------------------------------
def hour_of_day(M, hour_utc, side_, stop_atr, cost):
    d = M["daily"]; D = len(d)
    s = I.utc_slot(M, (hour_utc, 0)) - 1
    e, px = I.market_after(M, np.where(_valid(M) & (s >= 0), s, -1))
    side = np.full(D, side_)
    stop = px - side * stop_atr * d["atr"].to_numpy()
    return I.simulate(M, e, side, px, stop, np.full(D, np.nan), cost)
