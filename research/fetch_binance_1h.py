# Download 1-hour spot klines for several coins from Binance's public archive
# (data.binance.vision), SHA-256 checked, and save one close-stamped UTC CSV per coin:
#     data/coins/<SYMBOL>_1h.csv   (datetime,open,high,low,close,volume)
#
#     python fetch_binance_1h.py --symbols ETHUSDT,SOLUSDT --start 2017-08 --end 2026-11
#
# Months before a coin was listed simply return 404 and are skipped.
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import io
import os
import time
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "binance1h")
OUT = os.path.join(HERE, "data", "coins")
BASE = "https://data.binance.vision/data/spot/monthly/klines/{s}/1h/{s}-1h-{tag}.zip"


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == 3:
                raise
        except Exception:            # noqa: BLE001
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)


def fetch(sym, tag):
    path = os.path.join(RAW, "{}-1h-{}.zip".format(sym, tag))
    if not os.path.exists(path):
        url = BASE.format(s=sym, tag=tag)
        data = get(url)
        if data is None:
            return []
        want = get(url + ".CHECKSUM").decode().split()[0]
        if hashlib.sha256(data).hexdigest() != want:
            raise RuntimeError("checksum mismatch " + sym + " " + tag)
        with open(path, "wb") as f:
            f.write(data)
    with zipfile.ZipFile(path) as z:
        text = z.read(z.namelist()[0]).decode()
    rows = []
    for line in text.splitlines():
        p = line.split(",")
        if len(p) < 6 or not p[0][:1].isdigit():
            continue
        t = int(p[0])
        t = t / 1e6 if t > 1e14 else t / 1e3
        close = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t) + dt.timedelta(hours=1)
        rows.append((close, p[1], p[2], p[3], p[4], p[5]))
    return rows


def months(start, end):
    y, m = [int(x) for x in start.split("-")]
    ey, em = [int(x) for x in end.split("-")]
    while (y, m) <= (ey, em):
        yield "{}-{:02d}".format(y, m)
        m += 1
        if m == 13:
            y, m = y + 1, 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", required=True)
    ap.add_argument("--start", default="2017-08")
    ap.add_argument("--end", default="2026-11")
    a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for sym in a.symbols.split(","):
        tags = list(months(a.start, a.end))
        with cf.ThreadPoolExecutor(8) as ex:
            parts = list(ex.map(lambda t: fetch(sym, t), tags))
        rows = sorted(set(r for p in parts for r in p))
        with open(os.path.join(OUT, sym + "_1h.csv"), "w") as f:
            f.write("datetime,open,high,low,close,volume\n")
            for r in rows:
                f.write("{:%Y-%m-%d %H:%M:%S},{},{},{},{},{}\n".format(*r))
        print(sym, len(rows), "bars", rows[0][0] if rows else "-", rows[-1][0] if rows else "-", flush=True)


if __name__ == "__main__":
    main()
