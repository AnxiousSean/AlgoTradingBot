# Check the bot exactly as shipped (default settings = funded $25,000 account,
# ORB + quiet-market filter, 0.5% risk) on NAS100 2022-2026 with the real bot code.
#
#     python run_funded.py --procs 2
#
# Reports the out-of-sample stats at 1x and 1.5x costs and a one-year Monte Carlo
# of the funded account (no target: count firm breaches, the bot's own -7% stop,
# and the return after 252 trading days).
import argparse
import datetime as dt
import os
import random
import statistics

import run_research as rr

rr.INITIAL = 25000.0
rr.WARMUP_DAYS = 400


def one_year(trades, pool_days, runs=10000, days=252, seed=1):
    by_day = {}
    for t in trades:
        by_day.setdefault(t["day"], []).append(t["pnl"])
    pool = [by_day.get(d, []) for d in pool_days]
    rng = random.Random(seed)
    I = rr.INITIAL
    out = {"BREACH": 0, "STOPPED": 0}
    ends = []
    for _ in range(runs):
        eq, res = I, None
        for _d in range(days):
            day = pool[rng.randrange(len(pool))]
            start = eq
            for p in day:
                eq += p
                if eq <= start - 0.04 * I or eq <= 0.90 * I:
                    res = "BREACH"; break
                if eq <= start - 0.025 * I:
                    break
            if res:
                break
            if eq <= 0.93 * I:
                res = "STOPPED"; break
        if res:
            out[res] += 1
        ends.append(100.0 * (eq - I) / I)
    ends.sort()
    return {"breach": 100.0 * out["BREACH"] / runs, "stopped": 100.0 * out["STOPPED"] / runs,
            "median": statistics.median(ends), "p10": ends[int(0.10 * runs)], "p90": ends[int(0.90 * runs)],
            "profitable": 100.0 * sum(1 for e in ends if e > 0) / runs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args()
    import tl_prop_bot as tb
    one = rr.bars_for(1)
    cut_ny = tb.utc_to_ny(rr.split_date(one).to_pydatetime())
    cut_day = tb.trading_day_of(cut_ny)
    all_days = sorted(set(tb.trading_day_of(tb.utc_to_ny(t.to_pydatetime())) for t in one.index[::60]))
    oos_days = [x for x in all_days if x.weekday() < 5 and x >= cut_day]
    jobs = [("funded {}x".format(cm), 5, {}, rr.BASE_COST * cm) for cm in (1.0, 1.5)]
    res = {r["name"]: sorted(r["trades"], key=lambda t: t["entry_time_ny"]) for r in rr.run_many(jobs, a.procs)}
    L = ["# Funded $25,000 account check (bot defaults, NAS100, real bot code)", "",
         "Generated {}. Settings: the bot's defaults as shipped (ORB 5m + quiet-market filter, 0.5% = $125 risk, "
         "internal stops -2.5% day / -7% total, firm limits 4% daily / 10% static). Out-of-sample {} to {}; each calendar "
         "year a fresh $25,000 account.".format(dt.datetime.now().strftime("%Y-%m-%d %H:%M"), cut_day, one.index[-1].date()), "",
         "| Costs | Trades | Win % | PF | Net $ | Net % | Per year % | Max DD % | Worst day % | Lots (median) | Risk $ (median) |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    years = (oos_days[-1] - oos_days[0]).days / 365.25
    for cm in (1.0, 1.5):
        tr = rr.subset(res["funded {}x".format(cm)], cut_ny, None)
        m = rr.metrics(tr)
        lots = statistics.median(t["lots"] for t in tr)
        risk = statistics.median(abs(t["entry"] - t["initial_stop"]) * t["lots"] * 10.0 for t in tr)
        L.append("| {}x | {} | {:.1f} | {:.2f} | {:+,.0f} | {:+.1f} | {:+.1f} | {:.2f} | {:.2f} | {:.2f} | {:.0f} |".format(
            cm, m["trades"], m["win_rate"], m["pf"], m["net"], m["net_pct"], m["net_pct"] / years, m["max_dd_pct"],
            m["worst_day_pct"], lots, risk))
    mc = one_year(rr.subset(res["funded 1.5x"], cut_ny, None), oos_days)
    L += ["", "## One year on the funded account (Monte Carlo, 10,000 runs, 1.5x costs)", "",
          "- firm limit broken: {:.1f}%".format(mc["breach"]),
          "- bot's own -7% stop reached: {:.1f}%".format(mc["stopped"]),
          "- return after one year: median {:+.1f}%, bad case (10th pct) {:+.1f}%, good case (90th pct) {:+.1f}%".format(
              mc["median"], mc["p10"], mc["p90"]),
          "- profitable after one year in {:.0f}% of runs".format(mc["profitable"]), ""]
    out = os.path.join(rr.REPORTS, "funded_25k_check.md")
    with open(out, "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
