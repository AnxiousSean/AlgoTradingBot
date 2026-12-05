"""Research for the two strategies found in the December 2026 web search:

  NOISE  - intraday momentum out of the noise area (Zarattini, Aziz & Barbon 2024)
  VWAPMR - VWAP-band mean-reversion scalp (common retail scalping setup)

Defaults are taken from the paper / common practice and NOT tuned here.
Same data, costs, yearly fresh accounts, 70/30 split, Monte Carlo and
acceptance rules as run_research.py.

    python run_newstrats.py --which NOISE --procs 4
    python run_newstrats.py --which VWAPMR --procs 4
    python run_newstrats.py --which NOISE --market BTC --procs 4     # crypto (BTCUSD)

--market BTC uses data/BTC_1m.csv (Binance BTCUSDT, fetch_binance.py), the
BTCUSD preset (1 lot = 1 BTC, $1 per point, 1:2 leverage, 24-hour UTC day)
and a round-trip cost of 0.04% of price (1.5x = 0.06%).
"""
import argparse
import datetime as dt
import os
import statistics
import time

import run_research as rr

SPECS = {
    "NOISE": {
        "minutes": 5,
        "base": {"STRATEGY": "NOISE"},
        "variants": [("no trailing (fixed stop, exit at close)", {"NOISE_TRAIL": False})],
        "grid": [("NOISE_LOOKBACK_DAYS", 14, None, None), ("NOISE_BAND_MULT", 1.0, None, None),
                 ("NOISE_MIN_STOP_PCT", 0.10, None, None)],
        "random_vs": "no trailing (fixed stop, exit at close)",
        "about": ("5-minute bars. Noise area = average absolute move from the open at each time of day over the "
                  "last 14 days, around max/min(open, previous close). Decisions at :00 and :30 only: long above "
                  "the upper band and VWAP, short below the lower band and VWAP. Stop trails at max(upper band, "
                  "VWAP) (min for shorts), at least 0.10% of price at entry; all closed at 16:00. Risk 0.35% "
                  "($17.50) per trade, at most 3 entries a day. RANDOM baseline: same moments, random side, "
                  "fixed stop, exit at close - compare it with the 'no trailing' row."),
    },
    "VWAPMR": {
        "minutes": 1,
        "base": {"STRATEGY": "VWAPMR"},
        "variants": [],
        "grid": [("VWAPMR_BAND_SD", 2.0, None, None), ("VWAPMR_STOP_ATR", 0.25, None, None),
                 ("VWAPMR_MIN_RR", 1.0, None, None), ("VWAPMR_MAX_HOLD_MIN", 30, None, None)],
        "random_vs": None,
        "about": ("1-minute bars. Price stretches beyond VWAP +- 2 standard deviations, then a bar closes back "
                  "inside as a reversal bar: trade toward VWAP. Stop beyond the stretch by 0.25 x ATR(14) (at "
                  "least 0.03% of price), target VWAP if at least 1R away, 30-minute limit, 5-minute pause "
                  "between trades, at most 10 a day, risk 0.25% ($12.50). VWAP = session average typical price "
                  "(no real volume in CFD data)."),
    },
}


BTC_COST_PCT = 0.04          # round-trip cost, % of price (spread + commission estimate)
BTC_REF = 45000.0


def setup_market(market):
    """Point the shared research code at the chosen market. Returns extra settings."""
    if market == "BTC":
        os.environ["NAS100_CSV"] = os.path.join(rr.HERE, "data", "BTC_1m.csv")
        os.environ["COST_REF_PRICE"] = str(BTC_REF)
        rr.BASE_COST = BTC_COST_PCT / 100.0 * BTC_REF
        rr.VPP, rr.LEVERAGE, rr.EXEC_ALL_HOURS = 1.0, 2.0, True
        return {"INSTRUMENT_PRESET": "BTCUSD"}
    return {}


def build_jobs(which, extra=None, grid=True):
    sp = SPECS[which]
    m, base = sp["minutes"], dict(sp["base"], **(extra or {}))
    c1, c15 = rr.BASE_COST, rr.BASE_COST * 1.5
    jobs = [("{} NO COSTS".format(which), m, dict(base), 0.0)]
    for c, tag in ((c1, "1.0x"), (c15, "1.5x")):
        jobs.append(("{} {}".format(which, tag), m, dict(base), c))
        for vname, vs in sp["variants"]:
            jobs.append(("{} {} {}".format(which, vname, tag), m, dict(base, **vs), c))
    for sd in (1, 2, 3):
        jobs.append(("{} RANDOM seed{} 1.0x".format(which, sd), m, dict(base, RANDOM_DIRECTION=True, RANDOM_SEED=sd), c1))
    for label, s in (rr.grid_variants(base, sp["grid"]) if grid else []):
        jobs.append(("GRID " + label, m, s, c1))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--which", required=True, choices=sorted(SPECS))
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--mc-runs", type=int, default=10000)
    ap.add_argument("--market", default="NAS100", choices=["NAS100", "BTC"])
    ap.add_argument("--no-grid", action="store_true")
    a = ap.parse_args()
    W, sp = a.which, SPECS[a.which]
    extra = setup_market(a.market)
    one = rr.bars_for(1)
    cut_utc = rr.split_date(one)
    import tl_prop_bot as tb
    cut_ny = tb.utc_to_ny(cut_utc.to_pydatetime())
    oos_days = sorted(set(tb.trading_day_of(tb.utc_to_ny(t.to_pydatetime()))
                          for t in one.index[one.index >= cut_utc][::60]))
    oos_days = [d for d in oos_days if d.weekday() < 5]
    jobs = build_jobs(W, extra, grid=not a.no_grid)
    t0 = time.time()
    res = {r["name"]: r for r in rr.run_many(jobs, a.procs)}
    elapsed = time.time() - t0

    L = ["# {} research report ({})".format(W, a.market), ""]
    if a.market == "BTC":
        cost_txt = ("Market: BTCUSD (Binance BTCUSDT 1-minute data). 1 lot = 1 BTC, 1:2 leverage, 30% margin cap "
                    "(at most about $3,000 of BTC on $5,000). Day = 00:00-24:00 UTC, entries 00:15-23:00, all "
                    "closed 23:55; no new trades Friday afternoon to Monday morning (weekend rules). Costs: {}% "
                    "of price round trip; 1.5x = {}%.".format(BTC_COST_PCT, BTC_COST_PCT * 1.5))
    else:
        cost_txt = "Costs: 2.5 points round trip at NAS100 30,000 (scaled with price); 1.5x = 3.75 points."
    L.append("Generated {} from {} 1-minute bars, {} to {} UTC. In-sample before {:%Y-%m-%d} NY, out-of-sample "
             "after. {} backtests in {:.0f} s. {} Each calendar year is a fresh $5,000 account.".format(
                 dt.datetime.now().strftime("%Y-%m-%d %H:%M"), len(one), one.index[0], one.index[-1],
                 cut_ny, len(jobs), elapsed, cost_txt))
    L += ["", "Strategy: " + sp["about"] + (" (Times above are New York; on BTC the day is the UTC day.)"
                                            if a.market == "BTC" else ""), "",
          "Settings were fixed in advance (from the source / common practice); nothing was tuned on this data.", ""]
    names = [j[0] for j in jobs if not j[0].startswith("GRID")]
    for period, lo, hi in (("Out-of-sample", cut_ny, None), ("In-sample", None, cut_ny)):
        rows = [(n, rr.metrics(rr.subset(res[n]["trades"], lo, hi))) for n in names]
        L += ["## " + period, "", rr.table(rows), ""]
    L += ["## Monte Carlo (out-of-sample, 1.5x costs, {} runs, Step 1 target 8%)".format(a.mc_runs), "",
          "| Config | Pass % | Firm breach % | Bot -7% stop % | Unfinished % | Median days to pass | Verdict |",
          "|---|---:|---:|---:|---:|---:|---|"]
    verdicts = {}
    for n in names:
        if not n.endswith("1.5x"):
            continue
        tr = rr.subset(res[n]["trades"], cut_ny, None)
        mc = rr.monte_carlo(tr, oos_days, runs=a.mc_runs)
        v = rr.verdict(rr.metrics(tr), mc)
        verdicts[n] = v
        L.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            n, rr.fmt(mc["PASS"], 1), rr.fmt(mc["BREACH"], 1), rr.fmt(mc["STOPPED"], 1),
            rr.fmt(mc["UNFINISHED"], 1), rr.fmt(mc["median_days"], 0), v))
    L.append("")
    real_name = "{} {} 1.0x".format(W, sp["random_vs"]) if sp["random_vs"] else "{} 1.0x".format(W)
    L += ["## Real signal vs random direction (1x costs; real = '{}')".format(real_name), ""]
    for period, lo, hi in (("Out-of-sample", cut_ny, None), ("In-sample", None, cut_ny)):
        real = rr.metrics(rr.subset(res[real_name]["trades"], lo, hi))
        exps = [rr.metrics(rr.subset(res["{} RANDOM seed{} 1.0x".format(W, s)]["trades"], lo, hi)).get("expectancy_r", 0.0)
                for s in (1, 2, 3)]
        L.append("- {}: real {:+.3f} R over {} trades; random {} (mean {:+.3f}); real beats {} of 3.".format(
            period, real.get("expectancy_r", 0.0), real.get("trades", 0), ", ".join("{:+.3f}".format(e) for e in exps),
            statistics.mean(exps), len([e for e in exps if real.get("expectancy_r", 0.0) > e])))
    L.append("")
    rows = [("BASE (defaults)", rr.metrics(rr.subset(res[W + " 1.0x"]["trades"], None, cut_ny)))]
    for j in jobs:
        if j[0].startswith("GRID"):
            rows.append((j[0][5:], rr.metrics(rr.subset(res[j[0]]["trades"], None, cut_ny))))
    L += ["## Robustness: parameters +-20% (IN-SAMPLE, 1x costs)", "", rr.table(rows), ""]
    L += ["## Exit reasons and trades per day (full period, 1x costs)", ""]
    for n in (W + " NO COSTS", W + " 1.0x"):
        tr = res[n]["trades"]
        cnt = {}
        for t in tr:
            cnt[t["reason"]] = cnt.get(t["reason"], 0) + 1
        days = len(set(t["day"] for t in tr)) or 1
        held = statistics.median([t["held_min"] for t in tr if t["held_min"] is not None]) if tr else 0
        L.append("- **{}**: {} trades on {} days ({:.1f} per trading day); {}; median hold {:.0f} min; "
                 "{} adjusted for stop-in-fill-bar".format(n, len(tr), days, len(tr) / days,
                                                          ", ".join("{} {}".format(k, v) for k, v in sorted(cnt.items())),
                                                          held, res[n]["adjusted"]))
    L.append("")
    L += ["## Acceptance (OOS, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, "
          "MC breach < 15%)", ""]
    for n, v in verdicts.items():
        L.append("- {}: **{}**".format(n, v))
    # how much was really risked per trade (the margin cap can shrink positions)
    tr = res[W + " 1.0x"]["trades"]
    risks = [abs(t["entry"] - (t.get("initial_stop") or t["stop"])) * t["lots"] * rr.VPP for t in tr if t["entry"]]
    if risks:
        L += ["## Position size", "",
              "Planned risk per trade (1x costs, full period): median ${:.2f}, average ${:.2f} "
              "(target {}% of $5,000 = ${:.2f}). Lower than target means the margin cap or the minimum lot "
              "limited the position.".format(statistics.median(risks), statistics.mean(risks),
                                             0.25 if W == "VWAPMR" else 0.35,
                                             50.0 * (0.25 if W == "VWAPMR" else 0.35)), ""]
    suffix = "" if a.market == "NAS100" else "_" + a.market.lower()
    out = os.path.join(rr.REPORTS, W.lower() + suffix + "_report.md")
    with open(out, "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
