# ORB + quiet-market filter, tested with the REAL bot (tl_prop_bot.py) on NAS100.
#
#     python run_orb_vol.py --procs 4
#
# The idea was chosen on the fast screen's IN-SAMPLE years (2010-2021) and then
# seen to hold on NAS100 2022-2026 and on SPX500 (a market it was never tuned on).
# Here the bot's own implementation is checked the same way as every earlier
# strategy: yearly fresh $5,000 accounts, 1.5x costs, Monte Carlo, random-direction
# comparison. Risk per trade is chosen on in-sample Monte Carlo only.
import argparse
import datetime as dt
import os
import time

import run_research as rr

rr.WARMUP_DAYS = 400          # the filter needs about a year of daily history
RISKS = (0.35, 0.5)


def jobs():
    out = []
    for flt in (False, True):
        for risk in RISKS:
            for cm in (1.0, 1.5):
                out.append(("ORB vol{} risk{} {}x".format(int(flt), risk, cm), 5,
                            {"STRATEGY": "ORB", "ORB_VOL_FILTER": flt, "RISK_PER_TRADE_PCT": risk},
                            rr.BASE_COST * cm))
        for seed in (1, 2, 3):
            out.append(("ORB vol{} RANDOM{} 1.0x".format(int(flt), seed), 5,
                        {"STRATEGY": "ORB", "ORB_VOL_FILTER": flt, "RISK_PER_TRADE_PCT": 0.35,
                         "RANDOM_DIRECTION": True, "RANDOM_SEED": seed}, rr.BASE_COST))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--mc-runs", type=int, default=10000)
    a = ap.parse_args()
    import tl_prop_bot as tb
    one = rr.bars_for(1)
    cut_ny = tb.utc_to_ny(rr.split_date(one).to_pydatetime())
    all_days = sorted(set(tb.trading_day_of(tb.utc_to_ny(t.to_pydatetime())) for t in one.index[::60]))
    all_days = [x for x in all_days if x.weekday() < 5]
    cut_day = tb.trading_day_of(cut_ny)
    is_days = [x for x in all_days if x < cut_day]
    oos_days = [x for x in all_days if x >= cut_day]
    J = jobs()
    t0 = time.time()
    res = {r["name"]: sorted(r["trades"], key=lambda t: t["entry_time_ny"]) for r in rr.run_many(J, a.procs)}
    elapsed = time.time() - t0

    head = ("| Setting | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | "
            "Lose streak | MC pass % | MC bot -7% % | MC breach % | Median days |")
    sep = "|---|" + "---:|" * 14

    def row(name, tr, pool):
        m = rr.metrics(tr)
        if m["trades"] == 0:
            return "| {} | 0 |".format(name), m, None
        mc = rr.monte_carlo(tr, pool, runs=a.mc_runs)
        return ("| {} | {} | {} | {} | {} | {:+.3f} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            name, m["trades"], rr.fmt(m["win_rate"], 1), rr.fmt(m["avg_win_r"]), rr.fmt(m["avg_loss_r"]),
            m["expectancy_r"], rr.fmt(m["pf"]), rr.fmt(m["net_pct"]), rr.fmt(m["max_dd_pct"]),
            rr.fmt(m["worst_day_pct"]), m["losing_streak"], rr.fmt(mc["PASS"], 1), rr.fmt(mc["STOPPED"], 1),
            rr.fmt(mc["BREACH"], 1), rr.fmt(mc["median_days"], 0)), m, mc)

    L = ["# ORB + quiet-market filter (real bot, NAS100)", "",
         "Generated {} from {} 1-minute bars ({} to {} UTC); {} backtests in {:.0f} s. Each calendar year is a fresh "
         "$5,000 account with {} days of warm-up. In-sample before {}, out-of-sample after.".format(
             dt.datetime.now().strftime("%Y-%m-%d %H:%M"), len(one), one.index[0], one.index[-1], len(J), elapsed,
             rr.WARMUP_DAYS, cut_day), "",
         "Filter: trade the 5-minute ORB only when yesterday's daily ATR(14), as % of price, is at least its median "
         "over the last 252 trading days. Everything else is the same ORB as before (range stop, exit at 16:00, "
         "one trade a day).", ""]
    for per, lo, hi, pool in (("In-sample (2010-2021)", None, cut_ny, is_days),
                              ("Out-of-sample (2022-2026)", cut_ny, None, oos_days)):
        L += ["## " + per, "", head, sep]
        for flt in (0, 1):
            for risk in RISKS:
                for cm in (1.5, 1.0):
                    nm = "ORB vol{} risk{} {}x".format(flt, risk, cm)
                    label = "{} risk {}% {}x".format("FILTER" if flt else "no filter", risk, cm)
                    L.append(row(label, rr.subset(res[nm], lo, hi), pool)[0])
        L.append("")
        for flt in (0, 1):
            real = rr.metrics(rr.subset(res["ORB vol{} risk0.35 1.0x".format(flt)], lo, hi))["expectancy_r"]
            rnd = [rr.metrics(rr.subset(res["ORB vol{} RANDOM{} 1.0x".format(flt, s)], lo, hi)).get("expectancy_r", 0)
                   for s in (1, 2, 3)]
            L.append("- {}: real {:+.3f} R vs random {} (beats {} of 3)".format(
                "FILTER" if flt else "no filter", real, ", ".join("{:+.3f}".format(x) for x in rnd),
                sum(1 for x in rnd if real > x)))
        L.append("")
    # choose risk on in-sample MC pass rate (filter on, 1.5x), then verdict on OOS
    best = None
    for risk in RISKS:
        tr = rr.subset(res["ORB vol1 risk{} 1.5x".format(risk)], None, cut_ny)
        mc = rr.monte_carlo(tr, is_days, runs=a.mc_runs)
        key = (mc["PASS"], -mc["STOPPED"])
        if best is None or key > best[0]:
            best = (key, risk)
    risk = best[1]
    _, m, mc = row("x", rr.subset(res["ORB vol1 risk{} 1.5x".format(risk)], cut_ny, None), oos_days)
    L += ["## Verdict", "",
          "Risk chosen on in-sample Monte Carlo pass rate: **{}%**.".format(risk), "",
          "Out-of-sample, 1.5x costs: **{}**".format(rr.verdict(m, mc)), ""]
    out = os.path.join(rr.REPORTS, "orb_vol_report.md")
    with open(out, "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
