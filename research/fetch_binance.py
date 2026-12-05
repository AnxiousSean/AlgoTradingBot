"""Download free BTCUSDT 1-minute bars from Binance's public archive
(data.binance.vision) and save a close-stamped UTC CSV for the harness.

    python fetch_binance.py --start 2017-08 --end 2026-11 --days-after 2026-12-01:2026-12-04

Output: data/BTC_1m.csv (datetime,open,high,low,close,volume), datetime = bar CLOSE in UTC.
Binance spot BTCUSDT is not TradeLocker's BTCUSD CFD; prices track it closely
but spreads differ, so Studio's backtester stays the final check.
Each zip is checked against Binance's published SHA-256 checksum.
"""
import argparse
import datetime as dt
import hashlib
import io
import os
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "binance")
BASE = "https://data.binance.vision/data/spot/{kind}/klines/BTCUSDT/1m/BTCUSDT-1m-{tag}.zip"


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except Exception:          # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def fetch(kind, tag):
    out = os.path.join(RAW, "BTCUSDT-1m-{}.zip".format(tag))
    url = BASE.format(kind=kind, tag=tag)
    if not os.path.exists(out):
        data = get(url)
        want = get(url + ".CHECKSUM").decode().split()[0]
        if hashlib.sha256(data).hexdigest() != want:
            raise RuntimeError("checksum mismatch for " + tag)
        with open(out, "wb") as f:
            f.write(data)
    with zipfile.ZipFile(out) as z:
        return z.read(z.namelist()[0]).decode()


def parse(text):
    rows = []
    for line in text.splitlines():
        p = line.split(",")
        if len(p) < 6 or not p[0][:1].isdigit():
            continue                      # header line in some files
        t = int(p[0])
        t = t / 1e6 if t > 1e14 else t / 1e3      # microseconds from 2025, milliseconds before
        close_utc = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t) + dt.timedelta(minutes=1)
        rows.append((close_utc, float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5])))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2017-08")
    ap.add_argument("--end", default="2026-11")
    ap.add_argument("--days-after", default="", help="extra daily files FROM:TO (YYYY-MM-DD:YYYY-MM-DD)")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "BTC_1m.csv"))
    a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    y, m = [int(x) for x in a.start.split("-")]
    ey, em = [int(x) for x in a.end.split("-")]
    rows = []
    while (y, m) <= (ey, em):
        tag = "{}-{:02d}".format(y, m)
        got = parse(fetch("monthly", tag))
        print(tag, len(got), "bars")
        rows += got
        m += 1
        if m == 13:
            y, m = y + 1, 1
    if a.days_after:
        d0, d1 = [dt.date.fromisoformat(x) for x in a.days_after.split(":")]
        while d0 <= d1:
            got = parse(fetch("daily", d0.isoformat()))
            print(d0, len(got), "bars")
            rows += got
            d0 += dt.timedelta(days=1)
    rows.sort()
    with open(a.out, "w") as f:
        f.write("datetime,open,high,low,close,volume\n")
        last = None
        for r in rows:
            if r[0] == last:
                continue
            last = r[0]
            f.write("{:%Y-%m-%d %H:%M:%S},{:.2f},{:.2f},{:.2f},{:.2f},{:.4f}\n".format(*r))
    print("wrote", len(rows), "bars to", a.out)


if __name__ == "__main__":
    main()
