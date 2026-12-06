"""Intraday research engine: every trade is opened and closed inside one GFT day.

GFT day = 17:00 New York -> 17:00 New York (DST aware). Data is laid out as a
D x S matrix (days x 5-minute slots since day start), so a whole strategy
config is simulated with numpy in one pass.

Conservative fill rules (no look-ahead):
  * signals use CLOSED bars; market entries fill at the NEXT bar's open
  * stop-entry orders fill at max(level, bar open) (longs) when the bar trades through
  * protective stop is checked on the entry bar too; target is not
  * if stop and target are both touched in one bar -> stop (loss)
  * stops gap: exit at min(stop, open) for longs (max for shorts)
  * forced exit at the close of the bar ending 16:55 New York
  * cost: COST_SIDE fraction of price per side (spread + slippage)
"""
import numpy as np
import pandas as pd

NY = "America/New_York"
SLOT_MIN = 5
NSLOT = 300          # 25h max (DST fall-back day)


def load(path):
    return pd.read_parquet(path)


def build(df):
    """Return dict of matrices + per-day info."""
    utc = df.index
    ny = utc.tz_convert(NY)
    label = (ny + pd.Timedelta(hours=7)).tz_localize(None).normalize()      # day label
    labels = pd.DatetimeIndex(label.unique())
    starts = pd.DatetimeIndex([pd.Timestamp(d - pd.Timedelta(days=1) + pd.Timedelta(hours=17)).tz_localize(NY)
                               for d in labels]).tz_convert("UTC")
    ends = pd.DatetimeIndex([pd.Timestamp(d + pd.Timedelta(hours=17)).tz_localize(NY) for d in labels]).tz_convert("UTC")
    di = pd.Index(labels).get_indexer(label)
    slot = ((utc - starts[di]) / pd.Timedelta(minutes=SLOT_MIN)).astype(int).to_numpy()
    D = len(labels)
    M = {}
    for c in ("open", "high", "low", "close"):
        a = np.full((D, NSLOT), np.nan)
        a[di, slot] = df[c].to_numpy()
        M[c[0].upper()] = a
    nslots = ((ends - starts) / pd.Timedelta(minutes=SLOT_MIN)).astype(int).to_numpy()
    M["exit_slot"] = nslots - 2                  # bar 16:50-16:55 NY, closes 16:55
    M["days"] = labels
    M["starts"] = starts
    M["di"], M["slot"] = di, slot
    # daily OHLC over the GFT day
    O, H, L, C = M["O"], M["H"], M["L"], M["C"]
    with np.errstate(all="ignore"):
        first = np.argmax(~np.isnan(O), axis=1)
        dopen = O[np.arange(D), first]
        dhigh, dlow = np.nanmax(H, axis=1), np.nanmin(L, axis=1)
        last = NSLOT - 1 - np.argmax(~np.isnan(C[:, ::-1]), axis=1)
        dclose = C[np.arange(D), last]
    daily = pd.DataFrame({"open": dopen, "high": dhigh, "low": dlow, "close": dclose,
                          "bars": (~np.isnan(C)).sum(1)}, index=labels)
    pc = daily["close"].shift(1)
    tr = pd.concat([daily.high - daily.low, (daily.high - pc).abs(), (daily.low - pc).abs()], axis=1).max(axis=1)
    daily["atr"] = tr.rolling(14).mean().shift(1)           # known at day start
    daily["pdh"], daily["pdl"], daily["pdc"] = daily.high.shift(1), daily.low.shift(1), pc
    for n in (20, 50):
        daily["ema%d" % n] = daily.close.ewm(span=n, adjust=False).mean().shift(1)
    M["daily"] = daily
    return M


def to_matrix(M, series_values):
    a = np.full(M["O"].shape, np.nan)
    a[M["di"], M["slot"]] = series_values
    return a


def ny_slot(M, hhmm):
    """slot index (per day) of New York local time hh:mm on the day's calendar date
    (times >= 17:00 refer to the previous evening)."""
    h, m = hhmm
    out = np.empty(len(M["days"]), dtype=int)
    for k, d in enumerate(M["days"]):
        base = d - pd.Timedelta(days=1) if h >= 17 else d
        t = pd.Timestamp(base + pd.Timedelta(hours=h, minutes=m)).tz_localize(NY).tz_convert("UTC")
        out[k] = int((t - M["starts"][k]) / pd.Timedelta(minutes=SLOT_MIN))
    return out


def utc_slot(M, hhmm):
    h, m = hhmm
    out = np.empty(len(M["days"]), dtype=int)
    for k, d in enumerate(M["days"]):
        t = pd.Timestamp(d + pd.Timedelta(hours=h, minutes=m), tz="UTC")
        s = int((t - M["starts"][k]) / pd.Timedelta(minutes=SLOT_MIN))
        if s >= M["exit_slot"][k]:
            s -= 288
        out[k] = s
    return out


# ---------------------------------------------------------------- entries --
def first_true(mask):
    """index of first True per row, -1 if none"""
    any_ = mask.any(axis=1)
    idx = np.argmax(mask, axis=1)
    return np.where(any_, idx, -1)


def stop_entry(M, level, side, a, b):
    """stop order at `level` live from slot a..b inclusive. returns (slot, price)."""
    cols = np.arange(NSLOT)[None, :]
    win = (cols >= a[:, None]) & (cols <= b[:, None])
    with np.errstate(invalid="ignore"):
        hit = (M["H"] >= level[:, None]) if side > 0 else (M["L"] <= level[:, None])
    j = first_true(win & hit)
    D = len(j)
    o = M["O"][np.arange(D), np.clip(j, 0, None)]
    px = np.where(side > 0, np.maximum(level, o), np.minimum(level, o))
    return j, np.where(j >= 0, px, np.nan)


def market_after(M, signal_slot):
    """signal on CLOSED bar s -> fill at open of bar s+1"""
    D = len(signal_slot)
    e = np.where(signal_slot >= 0, signal_slot + 1, -1)
    px = M["O"][np.arange(D), np.clip(e, 0, NSLOT - 1)]
    bad = (e < 0) | np.isnan(px) | (e >= M["exit_slot"])
    return np.where(bad, -1, e), np.where(bad, np.nan, px)


# ------------------------------------------------------------- simulation --
def simulate(M, e, side, entry, stop, target, cost_side, exit_slot=None):
    """e: entry slot per day (-1 = no trade); side: +1/-1 per day.
    Returns DataFrame of trades with R multiples (net of cost)."""
    if exit_slot is None:
        exit_slot = M["exit_slot"]
    ok = (e >= 0) & np.isfinite(entry) & np.isfinite(stop) & (np.abs(entry - stop) > 0)
    ok &= np.sign(entry - stop) == side
    if not ok.any():
        return pd.DataFrame(columns=["day", "side", "R", "ret", "how"])
    rows = np.where(ok)[0]
    e, side, entry, stop = e[rows], side[rows], entry[rows], stop[rows]
    target = target[rows]
    xs = exit_slot[rows]
    O, H, L, C = M["O"][rows], M["H"][rows], M["L"][rows], M["C"][rows]
    cols = np.arange(NSLOT)[None, :]
    live = (cols >= e[:, None]) & (cols <= xs[:, None])
    lg = side[:, None] > 0
    with np.errstate(invalid="ignore"):
        sh = np.where(lg, L <= stop[:, None], H >= stop[:, None]) & live
        th = np.where(lg, H >= target[:, None], L <= target[:, None]) & live & (cols > e[:, None])
    si, ti = first_true(sh), first_true(th)
    si = np.where(si < 0, 10**6, si)
    ti = np.where(ti < 0, 10**6, ti)
    n = len(rows); ar = np.arange(n)
    exit_px = C[ar, xs].copy()
    how = np.array(["eod"] * n, dtype=object)
    # if last close missing, walk back
    miss = np.isnan(exit_px)
    if miss.any():
        for k in np.where(miss)[0]:
            seg = C[k, e[k]:xs[k] + 1]
            seg = seg[~np.isnan(seg)]
            exit_px[k] = seg[-1] if len(seg) else entry[k]
    st = (si <= ti) & (si < 10**6)
    if st.any():
        k = np.where(st)[0]
        o = O[k, si[k]]
        gap = np.where(side[k] > 0, np.minimum(stop[k], o), np.maximum(stop[k], o))
        gap = np.where(si[k] == e[k], stop[k], gap)    # entry bar: assume exactly the stop
        exit_px[k] = gap
        how[k] = "stop"
    tg = (ti < si) & (ti < 10**6)
    if tg.any():
        k = np.where(tg)[0]
        exit_px[k] = target[k]
        how[k] = "target"
    risk = np.abs(entry - stop)
    gross = side * (exit_px - entry)
    cost = 2 * cost_side * entry
    R = (gross - cost) / risk
    return pd.DataFrame({"day": M["days"][rows], "side": side, "entry": entry, "exit": exit_px,
                         "R": R, "ret": (gross - cost) / entry, "how": how,
                         "risk_pct": risk / entry})


def stats(t):
    if len(t) == 0:
        return dict(n=0, wr=np.nan, pf=np.nan, avgR=np.nan, maxddR=np.nan, worst_day=np.nan)
    R = t["R"].to_numpy()
    w, l = R[R > 0].sum(), -R[R < 0].sum()
    cum = np.cumsum(R)
    dd = (np.maximum.accumulate(np.concatenate([[0], cum])) - np.concatenate([[0], cum])).max()
    return dict(n=len(R), wr=(R > 0).mean(), pf=(w / l if l > 0 else np.inf), avgR=R.mean(),
                maxddR=dd, worst_day=t.groupby("day")["R"].sum().min())
