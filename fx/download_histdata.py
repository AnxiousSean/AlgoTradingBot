"""Download HistData.com free M1 bid bars (ASCII) for the configured pairs.

Polite: one request at a time with a pause, cached (an existing zip is never fetched again).
The zips are untrusted input: they are written to data/fx/raw/histdata/ only and never executed.
Usage: .venv/bin/python -I fx/download_histdata.py [PAIR ...]
"""
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fx import config as C  # noqa: E402

BASE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/"
PAUSE_S = 2.0


def _get(url, data=None, referer=None):
    req = urllib.request.Request(url, data=data)
    if referer:
        req.add_header("Referer", referer)
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read(), r.headers.get("Content-Type", "")


def fetch(pair, year, month=None):
    tag = "%d%02d" % (year, month) if month else "%d" % year
    out = os.path.join(C.RAW, "HISTDATA_%s_M1_%s.zip" % (pair, tag))
    if os.path.exists(out) and os.path.getsize(out) > 10_000:
        return out, "cached"
    page = BASE + pair.lower() + "/" + str(year) + ("/" + str(month) if month else "")
    html, _ = _get(page)
    m = re.search(rb'name="tk" id="tk" value="([0-9a-f]+)"', html)
    if not m:
        raise RuntimeError("no download token on " + page)
    form = urllib.parse.urlencode({"tk": m.group(1).decode(), "date": str(year), "datemonth": tag,
                                   "platform": "ASCII", "timeframe": "M1", "fxpair": pair}).encode()
    time.sleep(PAUSE_S / 2)
    body, ctype = _get("https://www.histdata.com/get.php", data=form, referer=page)
    if not body.startswith(b"PK"):
        raise RuntimeError("not a zip for %s %s (%s, %d bytes)" % (pair, tag, ctype, len(body)))
    tmp = out + ".part"
    with open(tmp, "wb") as f:
        f.write(body)
    os.replace(tmp, out)
    return out, "%d KB" % (len(body) // 1024)


def main(pairs):
    os.makedirs(C.RAW, exist_ok=True)
    jobs = [(p, y, None) for p in pairs for y in range(C.FIRST_YEAR, C.LAST_FULL_YEAR + 1)]
    y, months = C.CURRENT_YEAR_MONTHS
    jobs += [(p, y, m) for p in pairs for m in months]
    fails = []
    for i, (p, yr, mo) in enumerate(jobs, 1):
        for attempt in range(3):
            try:
                path, info = fetch(p, yr, mo)
                print("[%d/%d] %s %s%s %s" % (i, len(jobs), p, yr, "/%02d" % mo if mo else "", info), flush=True)
                if info != "cached":
                    time.sleep(PAUSE_S)
                break
            except Exception as e:
                print("  retry %d %s %s %s: %s" % (attempt + 1, p, yr, mo, e), flush=True)
                time.sleep(10 * (attempt + 1))
        else:
            fails.append((p, yr, mo))
    print("DONE. failures:", fails if fails else "none", flush=True)


if __name__ == "__main__":
    main([a.upper() for a in sys.argv[1:]] or C.ALL_PAIRS)
