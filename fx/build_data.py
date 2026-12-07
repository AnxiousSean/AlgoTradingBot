"""Parse HistData M1 zips -> validated UTC M1 parquet -> M15 / H1 / H4 parquet + quality report.

HistData's own docs say "EST without DST", but the data says otherwise: the weekly open is at
17:00 and the NFP spike at 08:30 on the raw clock in summer AND winter (checked 2019, 2024), so
the raw clock is New York LOCAL time (DST-aware). We convert with America/New_York -> UTC and
VERIFY it: the weekly open must land on 17:00 New York. Bars are labelled with their OPEN time in UTC.
Usage: .venv/bin/python -I fx/build_data.py [PAIR ...]
"""
import glob
import io
import json
import os
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import config as C  # noqa: E402
from fx import timeutil as T  # noqa: E402

TFS = {"M15": "15min", "H1": "1h", "H4": "4h"}


def read_zip(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError("%s: expected one csv, got %s" % (path, names))
        raw = z.read(names[0])
    df = pd.read_csv(io.BytesIO(raw), sep=";", header=None,
                     names=["ts", "open", "high", "low", "close", "volume"],
                     dtype={"ts": str})
    ts = pd.DatetimeIndex(pd.to_datetime(df["ts"], format="%Y%m%d %H%M%S"))
    ts = ts.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
    df["ts"] = ts.tz_convert("UTC").tz_localize(None)
    df = df[df["ts"].notna()]
    return df


def ny_week_mask(idx):
    """vectorised fx_week_open_utc"""
    utc = idx.tz_localize("UTC")
    ny = utc.tz_convert("America/New_York")   # harness only; the bot uses fx.timeutil
    wd, h = ny.day_of_week, ny.hour
    closed = (wd == 5) | ((wd == 4) & (h >= 17)) | ((wd == 6) & (h < 17))
    return ~np.asarray(closed)


def build_pair(pair):
    files = sorted(glob.glob(os.path.join(C.RAW, "HISTDATA_%s_M1_*.zip" % pair)))
    if not files:
        raise FileNotFoundError(pair)
    df = pd.concat([read_zip(f) for f in files], ignore_index=True)
    q = {"pair": pair, "files": len(files), "rows_raw": int(len(df))}
    df = df.sort_values("ts")
    dup = df.duplicated("ts", keep="last")
    q["duplicates_dropped"] = int(dup.sum())
    df = df[~dup].set_index("ts")

    bad = (df["high"] < df[["open", "close"]].max(axis=1)) | (df["low"] > df[["open", "close"]].min(axis=1)) \
        | (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    q["ohlc_inconsistent_fixed"] = int(bad.sum())
    if bad.any():   # repair: widen high/low to contain open/close
        df.loc[bad, "high"] = df.loc[bad, ["open", "high", "close"]].max(axis=1)
        df.loc[bad, "low"] = df.loc[bad, ["open", "low", "close"]].min(axis=1)

    wk = ny_week_mask(df.index)
    q["weekend_bars_dropped"] = int((~wk).sum())
    q["weekend_bar_examples"] = [str(t) for t in df.index[~wk][:5]]
    df = df[wk]

    # timezone check: first bar after each >24h gap should be Sun 17:00 New York
    gaps = df.index.to_series().diff()
    opens = df.index[gaps > pd.Timedelta(hours=24)]
    ny_open = opens.tz_localize("UTC").tz_convert("America/New_York")
    hrs = pd.Series(ny_open.hour).value_counts().to_dict()
    q["week_open_hour_NY_counts"] = {int(k): int(v) for k, v in hrs.items()}
    q["week_open_at_17NY_pct"] = round(100.0 * (ny_open.hour == 17).mean(), 1) if len(opens) else None

    # missing minutes inside the trading week (excluding weekend gaps)
    inweek = gaps[(gaps > pd.Timedelta(minutes=1)) & (gaps <= pd.Timedelta(hours=24))]
    q["intraweek_gaps_over_15min"] = int((inweek > pd.Timedelta(minutes=15)).sum())
    q["intraweek_gaps_over_60min"] = int((inweek > pd.Timedelta(minutes=60)).sum())
    q["largest_intraweek_gaps"] = [(str(t - g), str(t), str(g)) for t, g in
                                   inweek.sort_values(ascending=False).head(8).items()]

    # spikes: 1-minute move > 30x the median absolute 1-minute move that fully reverts next minute
    r = np.log(df["close"]).diff()
    med = r.abs().rolling(1440, min_periods=100).median()
    spike = (r.abs() > 30 * med) & (r.shift(-1).abs() > 30 * med) & (np.sign(r) != np.sign(r.shift(-1)))
    q["spike_bars_flagged"] = int(spike.sum())
    q["spike_examples"] = [str(t) for t in df.index[spike][:5]]

    # coverage per year: share of expected trading minutes present
    cov = {}
    for y, g in df.groupby(df.index.year):
        full = pd.date_range("%d-01-01" % y, "%d-01-01" % (y + 1), freq="1min", inclusive="left")
        exp = int(ny_week_mask(full).sum())
        cov[int(y)] = round(100.0 * len(g) / exp, 1)
    q["coverage_pct_by_year"] = cov
    q["first"], q["last"], q["rows_clean"] = str(df.index[0]), str(df.index[-1]), int(len(df))

    os.makedirs(C.BARS, exist_ok=True)
    df = df[["open", "high", "low", "close"]].astype("float64")
    df.to_parquet(os.path.join(C.BARS, "%s_M1.parquet" % pair))
    for tf, rule in TFS.items():
        agg = df.resample(rule, label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"})
        agg["n_m1"] = df["close"].resample(rule, label="left", closed="left").count()
        agg = agg[agg["n_m1"] > 0]
        agg.to_parquet(os.path.join(C.BARS, "%s_%s.parquet" % (pair, tf)))
        q["bars_" + tf] = int(len(agg))
        if tf == "H1":   # share of in-week hours that have a bar, by year
            miss = {}
            for y, g in agg.groupby(agg.index.year):
                full = pd.date_range("%d-01-01" % y, "%d-01-01" % (y + 1), freq="1h", inclusive="left")
                full = full[(full >= df.index[0]) & (full <= df.index[-1])]
                exp = full[ny_week_mask(full)]
                miss[int(y)] = round(100.0 * (1 - len(g.index.intersection(exp)) / max(len(exp), 1)), 2)
            q["H1_missing_pct_by_year"] = miss
    return q


def main(pairs):
    os.makedirs(C.REPORTS, exist_ok=True)
    out = os.path.join(C.REPORTS, "data_quality.json")
    allq = {}
    if os.path.exists(out):
        with open(out) as f:
            allq = json.load(f)
    for p in pairs:
        q = build_pair(p)
        allq[p] = q
        print(json.dumps({k: q[k] for k in ("pair", "rows_clean", "duplicates_dropped", "weekend_bars_dropped",
                                             "week_open_at_17NY_pct", "intraweek_gaps_over_60min",
                                             "spike_bars_flagged", "coverage_pct_by_year")}), flush=True)
        with open(out, "w") as f:
            json.dump(allq, f, indent=1)


if __name__ == "__main__":
    main([a.upper() for a in sys.argv[1:]] or C.ALL_PAIRS)
