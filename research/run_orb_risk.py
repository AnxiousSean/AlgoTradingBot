"""Option C: lower ORB risk + losing-streak pause.

Selection is made on IN-SAMPLE only (2010-2021); the chosen setting is then
checked once on OUT-OF-SAMPLE (2022-2026).

    python run_orb_risk.py --procs 4

ORB trades at most once a day and a pause only removes trades, so pause
variants are applied to the full trade list afterwards (and inside the Monte
Carlo, day by day). One in-bot run with the pause switched on checks that the
bot's own pause gives the same trades.
"""
import argparse
import datetime as dt
import os
import random
import statistics
import time

import run_research as rr

RISKS = (0.25, 0.35, 0.5)
PAUSES = [(0, 0), (3, 1), (4, 1), (5, 1), (3, 2), (4, 2)]      # (losses in a row, extra days)
BASE = {"STRATEGY": "ORB"}
CHECK = (0.35, 4, 1)


def jobs():
    out = []
    for r in RISKS:
        for cm in (1.0, 1.5):
            out.append(("ORB risk{} {}x".format(r, cm), 5, dict(BASE, RISK_PER_TRADE_PCT=r), rr.BASE_COST * cm))
    r, n, d = CHECK
    out.append(("ORB risk{} pause{}/{} IN-BOT 1.5x".format(r, n, d), 5,
                dict(BASE, RISK_PER_TRADE_PCT=r, PAUSE_AFTER_LOSSES=n, PAUSE_DAYS=d), rr.BASE_COST * 1.5))
    return out


def apply_pause(trades, days, n, d):
    if n <= 0:
        return list(trades)
    by_day = {}
    for t in trades:
        by_day.setdefault(t["day"], []).append(t)
    out, streak, left = [], 0, 0
    for day in days:
        paused = left > 0
        if paused:
            left -= 1
        for t in by_day.get(day, []):
            if paused:
                continue
            out.append(t)
            streak = streak + 1 if t["pnl"] < 0 else 0
            if streak >= n:
                paused, left, streak = True, d, 0
    return out


def monte_carlo(trades, pool_days, n, d, runs, target_pct=8.0, max_days=750, seed=1,
                internal_daily=2.5, internal_total=7.0, firm_daily=4.0, firm_max=10.0, min_days=3):
    """Same as run_research.monte_carlo, plus the losing-streak pause applied as
    the resampled days are walked forward."""
    by_day = {}
    for t in trades:
        by_day.setdefault(t["day"], []).append(t["pnl"])
    pool = [by_day.get(x, []) for x in pool_days]
    rng = random.Random(seed)
    I = rr.INITIAL
    target, floor, stop_floor = I * (1 + target_pct / 100), I * (1 - firm_max / 100), I * (1 - internal_total / 100)
    out = {"PASS": 0, "BREACH": 0, "STOPPED": 0, "UNFINISHED": 0}
    days_to_pass = []
    for _ in range(runs):
        eq, traded, streak, left, result = I, 0, 0, 0, "UNFINISHED"
        for day_i in range(1, max_days + 1):
            day = pool[rng.randrange(len(pool))]
            paused = left > 0
            if paused:
                left -= 1
            start = eq
            a_int = internal_daily / 100 * min(I, start)
            a_firm = firm_daily / 100 * min(I, start)
            took = False
            for p in day:
                if paused:
                    break
                took = True
                eq += p
                streak = streak + 1 if p < 0 else 0
                if eq <= start - a_firm or eq <= floor:
                    result = "BREACH"
                    break
                if eq <= start - a_int:
                    break
                if n > 0 and streak >= n:
                    paused, left, streak = True, d, 0
            traded += 1 if took else 0
            if result == "BREACH":
                break
            if eq <= stop_floor:
                result = "STOPPED"
                break
            if eq >= target and traded >= min_days:
                result = "PASS"
                days_to_pass.append(day_i)
                break
        out[result] += 1
    res = {k: 100.0 * v / runs for k, v in out.items()}
    res["median_days"] = statistics.median(days_to_pass) if days_to_pass else None
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--mc-runs", type=int, default=10000)
    ap.add_argument("--out", default="orb_option_c_report.md")
    a = ap.parse_args()
    import tl_prop_bot as tb
    one = rr.bars_for(1)
    cut_utc = rr.split_date(one)
    cut_ny = tb.utc_to_ny(cut_utc.to_pydatetime())
    all_days = sorted(set(tb.trading_day_of(tb.utc_to_ny(t.to_pydatetime())) for t in one.index[::60]))
    all_days = [x for x in all_days if x.weekday() < 5]
    cut_day = tb.trading_day_of(cut_ny)
    is_days = [x for x in all_days if x < cut_day]
    oos_days = [x for x in all_days if x >= cut_day]

    J = jobs()
    t0 = time.time()
    res = {r["name"]: r for r in rr.run_many(J, a.procs)}
    elapsed = time.time() - t0

    def variant(risk, n, d, cm, lo, hi, pool):
        tr = sorted(res["ORB risk{} {}x".format(risk, cm)]["trades"], key=lambda t: t["entry_time_ny"])
        tr = apply_pause(tr, all_days, n, d)
        sub = rr.subset(tr, lo, hi)
        return rr.metrics(sub), monte_carlo(sub, pool, n, d, a.mc_runs), sub

    def name(risk, n, d):
        return "risk {}%{}".format(risk, ", pause after {} losses +{}d".format(n, d) if n else ", no pause")

    L = ["# Option C: lower ORB risk + losing-streak pause", ""]
    L.append("Generated {} from {} 1-minute bars ({} to {} UTC); {} backtests in {:.0f} s. "
             "ORB 5m, range stop, 1.5x costs unless stated. Each calendar year is a fresh $5,000 account. "
             "Monte Carlo: {} runs resampling days of the same period, Step 1 target 8%, bot stops at "
             "-2.5% a day and -7% total, firm limits 4% daily / 10% static, streak pause applied as days "
             "are walked forward.".format(dt.datetime.now().strftime("%Y-%m-%d %H:%M"), len(one), one.index[0],
                                          one.index[-1], len(J), elapsed, a.mc_runs))
    L.append("")
    L.append("Pause rule: after N losing trades in a row, no new trades for the rest of that day and the next "
             "D trading days; the count then starts again. Lot size never increases after a loss.")
    L.append("")
    head = ("| Setting | Trades | Win % | PF | Net % | Max DD % | Worst day % | Lose streak | "
            "MC pass % | MC bot -7% stop % | MC breach % | Median days to pass |")
    sep = "|---|" + "---:|" * 11

    def row(nm, m, mc):
        return "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            nm, m["trades"], rr.fmt(m["win_rate"], 1), rr.fmt(m["pf"]), rr.fmt(m["net_pct"]),
            rr.fmt(m["max_dd_pct"]), rr.fmt(m["worst_day_pct"]), m["losing_streak"], rr.fmt(mc["PASS"], 1),
            rr.fmt(mc["STOPPED"], 1), rr.fmt(mc["BREACH"], 1), rr.fmt(mc["median_days"], 0))

    # ---- in-sample: choose
    L += ["## Step 1 - choose on IN-SAMPLE (2010-2021, 1.5x costs)", "", head, sep]
    best = None
    for risk in RISKS:
        for n, d in PAUSES:
            m, mc, _ = variant(risk, n, d, 1.5, None, cut_ny, is_days)
            L.append(row(name(risk, n, d), m, mc))
            key = (mc["PASS"], -mc["STOPPED"])
            if best is None or key > best[0]:
                best = (key, risk, n, d)
    _, br, bn, bd = best
    L += ["", "Rule fixed before looking at out-of-sample: pick the highest in-sample Monte Carlo pass rate "
          "(ties: fewer -7% stops). **Chosen: {}.**".format(name(br, bn, bd)), ""]

    # ---- out-of-sample: confirm once
    L += ["## Step 2 - check the chosen setting ONCE on OUT-OF-SAMPLE (2022-2026)", "", head, sep]
    m15, mc15, sub15 = variant(br, bn, bd, 1.5, cut_ny, None, oos_days)
    m10, mc10, _ = variant(br, bn, bd, 1.0, cut_ny, None, oos_days)
    L.append(row(name(br, bn, bd) + " 1.5x", m15, mc15))
    L.append(row(name(br, bn, bd) + " 1.0x", m10, mc10))
    mb, mcb, _ = variant(0.5, 0, 0, 1.5, cut_ny, None, oos_days)
    L.append(row("previous default: " + name(0.5, 0, 0) + " 1.5x", mb, mcb))
    L.append("")
    L.append("Verdict for the chosen setting (OOS, 1.5x): **{}**".format(rr.verdict(m15, mc15)))
    L.append("")

    # ---- all variants OOS, for transparency only
    L += ["## For reference only: every setting on OUT-OF-SAMPLE (1.5x)", "",
          "Not used for choosing; shown so it is visible whether the choice was lucky or typical.", "", head, sep]
    for risk in RISKS:
        for n, d in PAUSES:
            m, mc, _ = variant(risk, n, d, 1.5, cut_ny, None, oos_days)
            L.append(row(name(risk, n, d), m, mc))
    L.append("")

    # ---- check in-bot pause
    r, n, d = CHECK
    bot = rr.metrics(res["ORB risk{} pause{}/{} IN-BOT 1.5x".format(r, n, d)]["trades"])
    off = rr.metrics(apply_pause(sorted(res["ORB risk{} 1.5x".format(r)]["trades"], key=lambda t: t["entry_time_ny"]),
                                 all_days, n, d))
    L += ["## Check: the bot's own pause vs the offline pause (full period, {})".format(name(r, n, d)), "",
          "- in the bot: {} trades, net {:+.2f}%, PF {}".format(bot["trades"], bot["net_pct"], rr.fmt(bot["pf"])),
          "- applied afterwards: {} trades, net {:+.2f}%, PF {}".format(off["trades"], off["net_pct"], rr.fmt(off["pf"])),
          ""]
    out = os.path.join(rr.REPORTS, a.out)
    with open(out, "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote", out, "chosen", br, bn, bd)


if __name__ == "__main__":
    main()
