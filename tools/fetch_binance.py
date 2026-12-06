"""Download Binance spot klines (public archive data.binance.vision) -> parquet.

Usage: python -I tools/fetch_binance.py BTCUSDT 5m 2019-01 2026-10
Output: data/crypto/<SYMBOL>_<interval>.parquet  (UTC, columns open high low close volume)
Raw zips go to data/raw/binance/<SYMBOL>/ (untrusted downloads, parsed as CSV only).
"""
import io, os, sys, time, zipfile, urllib.request
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
URL = "https://data.binance.vision/data/spot/monthly/klines/{s}/{i}/{s}-{i}-{y}-{m:02d}.zip"
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "qv", "n", "tb", "tq", "ig"]


def months(a, b):
    y, m = map(int, a.split("-")); y2, m2 = map(int, b.split("-"))
    while (y, m) <= (y2, m2):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def main(sym, itv, a, b):
    raw = os.path.join(ROOT, "data", "raw", "binance", sym); os.makedirs(raw, exist_ok=True)
    frames = []
    for y, m in months(a, b):
        fn = os.path.join(raw, f"{sym}-{itv}-{y}-{m:02d}.zip")
        if not os.path.exists(fn):
            try:
                with urllib.request.urlopen(URL.format(s=sym, i=itv, y=y, m=m), timeout=60) as r:
                    open(fn, "wb").write(r.read())
            except Exception as e:
                print(f"skip {y}-{m:02d}: {e}"); continue
            time.sleep(0.2)
        with zipfile.ZipFile(fn) as z:
            df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, names=COLS)
        if not str(df.iloc[0, 0]).isdigit():          # some files have a header row
            df = df.iloc[1:]
        t = pd.to_numeric(df["open_time"])
        unit = "us" if t.iloc[0] > 1e14 else "ms"     # Binance switched to microseconds in 2025
        df.index = pd.to_datetime(t, unit=unit, utc=True)
        frames.append(df[["open", "high", "low", "close", "volume"]].astype(float))
    out = pd.concat(frames).sort_index()
    out = out[~out.index.duplicated()]
    os.makedirs(os.path.join(ROOT, "data", "crypto"), exist_ok=True)
    p = os.path.join(ROOT, "data", "crypto", f"{sym}_{itv}.parquet")
    out.to_parquet(p)
    step = pd.Timedelta(itv.replace("m", "min"))
    gaps = (out.index.to_series().diff() > step).sum()
    print(f"{sym} {itv}: {len(out)} bars {out.index[0]} -> {out.index[-1]}, gaps={gaps} -> {p}")


DAILY_URL = "https://data.binance.vision/data/spot/daily/klines/{s}/{i}/{s}-{i}-{d}.zip"


def fetch_daily(sym, itv, start, end):
    """Daily archive files (available up to yesterday) -> DataFrame. Cached in data/raw/binance_daily."""
    raw = os.path.join(ROOT, "data", "raw", "binance_daily", sym); os.makedirs(raw, exist_ok=True)
    frames = []
    for day in pd.date_range(start, end, freq="D"):
        d = day.strftime("%Y-%m-%d")
        fn = os.path.join(raw, f"{sym}-{itv}-{d}.zip")
        if not os.path.exists(fn):
            try:
                with urllib.request.urlopen(DAILY_URL.format(s=sym, i=itv, d=d), timeout=60) as r:
                    open(fn, "wb").write(r.read())
            except Exception as e:
                print(f"  {sym} {d}: not available ({e})"); continue
            time.sleep(0.1)
        with zipfile.ZipFile(fn) as z:
            df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), header=None, names=COLS)
        if not str(df.iloc[0, 0]).isdigit():
            df = df.iloc[1:]
        t = pd.to_numeric(df["open_time"])
        df.index = pd.to_datetime(t, unit="us" if t.iloc[0] > 1e14 else "ms", utc=True)
        frames.append(df[["open", "high", "low", "close", "volume"]].astype(float))
    return pd.concat(frames).sort_index() if frames else pd.DataFrame()


if __name__ == "__main__":
    main(*sys.argv[1:5])
