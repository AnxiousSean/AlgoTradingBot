"""Forward-test comparison: what the bots did live (demo) vs what the backtest expected.

Usage:
  .venv/bin/python tools/forward_compare.py --logs logs/ --from 2026-12-08 [--to 2026-12-21]
         [--history tradelocker_history.csv] [--offset-hours 0]

Inputs
  --logs     folder with the Studio log text you saved (any *.log / *.txt). Only lines that
             start with "PDB|" are read, so pasting extra text is harmless. Duplicates are ignored.
  --history  optional TradeLocker account-history export (CSV). Used to reconcile the real
             P&L and to catch trades the bots did not make (manual trades, another bot).
  --offset-hours  DATA_UTC_OFFSET_HOURS used in the bots (log timestamps = UTC + offset).

What it does
  1. Rebuilds the live trades from the bot logs (ORDER / FILL / EXIT / TRADE lines).
  2. Downloads Binance 5m data for the period (+60 days warm-up) and runs the SAME Studio
     files (tradelocker_bot_<SYM>.py, same CONFIG) locally -> the expected trades.
  3. Matches live vs expected by coin + GFT trading day and reports missed / extra trades,
     entry & exit slippage, exit-type agreement, R difference, and the bot's breakout levels
     vs Binance (a large gap there = wrong timezone or a different price feed).
  4. Safety checks: hedging, combined open risk vs Goat Guard ($500 on $25k), daily realized
     loss, profit taken in < 120 s, profitable payout days (>= $125), ERROR/ALERT/GUARD lines.
  5. Prints a verdict against the go-live criteria in DEMO_CHECKLIST.md and writes
     reports/forward/<to>_report.md and _trades.csv.
"""
import argparse, contextlib, glob, importlib.util, io, os, re, sys
import numpy as np, pandas as pd
import backtrader as bt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fetch_binance as FB

SYMS = {"BTCUSD": "BTCUSDT", "ETHUSD": "ETHUSDT", "SOLUSD": "SOLUSDT", "XRPUSD": "XRPUSDT"}
COST_SIDE = 0.0003            # research assumption (spread + slippage per side)
CRIT = {"match_rate": 0.90, "extra_rate": 0.10, "median_entry_slip_bp": 5.0, "level_gap_bp": 15.0}


# ------------------------------------------------------------------ helpers --
def load_bot(sym):
    path = os.path.join(ROOT, f"tradelocker_bot_{sym}.py")
    spec = importlib.util.spec_from_file_location("fwd_" + sym, path)
    m = importlib.util.module_from_spec(spec); sys.modules["fwd_" + sym] = m; spec.loader.exec_module(m)
    return m


def gday(m, ts_utc):
    return pd.Timestamp(m.gft_day(m.utc_to_ny(ts_utc.to_pydatetime().replace(tzinfo=None))))


LINE = re.compile(r"^PDB\|([^|]+)\|([^|]+)\|([A-Z]+)\|(.*)$")
NUM = r"([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?\d+)?)"


def parse_logs(folder, offset_h):
    lines = set()
    for p in sorted(glob.glob(os.path.join(folder, "**", "*"), recursive=True)):
        if os.path.isfile(p) and p.lower().endswith((".log", ".txt")):
            for ln in open(p, errors="replace"):
                ln = ln.strip()
                if ln.startswith("PDB|"):
                    lines.add(ln)
    rows = []
    for ln in lines:
        m = LINE.match(ln)
        if not m:
            continue
        sym, ts, tag, msg = m.groups()
        try:
            t = pd.Timestamp(ts) - pd.Timedelta(hours=offset_h)
        except Exception:
            continue
        rows.append(dict(sym=sym, t=t, tag=tag, msg=msg))
    ev = pd.DataFrame(rows)
    if ev.empty:
        return ev, pd.DataFrame()
    order = {"ORDER": 0, "CANCEL": 1, "FILL": 2, "EXIT": 1, "TRADE": 3}
    ev["o"] = ev.tag.map(order).fillna(5)
    ev = ev.sort_values(["sym", "t", "o"]).reset_index(drop=True)
    trades, flags = [], []
    for sym, g in ev.groupby("sym"):
        plan, opn, reason = None, [], "time"
        for r in g.itertuples():
            if r.tag == "ORDER":
                mm = re.search(r"(BUY|SELL) stop-entry " + NUM + r" size " + NUM + r" stop " + NUM, r.msg)
                if mm:
                    plan = dict(side=1 if mm.group(1) == "BUY" else -1, level=float(mm.group(2)),
                                size=float(mm.group(3)), stop=float(mm.group(4)), t=r.t)
            elif r.tag == "FILL" and "entry" in r.msg:
                mm = re.search(r"entry (LONG|SHORT) @ " + NUM + r" size " + NUM, r.msg)
                if mm:
                    side = 1 if mm.group(1) == "LONG" else -1
                    if opn:
                        kind = "HEDGING (opposite)" if any(o["side"] != side for o in opn) else "second position (pyramiding)"
                        flags.append(f"{sym}: {kind} opened at {r.t} while a position was open")
                    opn.append(dict(sym=sym, side=side, entry=float(mm.group(2)), size=abs(float(mm.group(3))),
                                    entry_time=r.t, level=plan["level"] if plan else np.nan,
                                    stop=plan["stop"] if plan else np.nan))
                    reason = "time"
            elif r.tag == "EXIT":
                reason = "time"
            elif r.tag == "GUARD" and opn:
                reason = "guard"
            elif r.tag == "FILL" and opn and ("STOP hit" in r.msg or "exit @" in r.msg):
                mm = re.search(r"@ " + NUM, r.msg)
                cur = opn.pop()
                cur.update(exit=float(mm.group(1)), exit_time=r.t, how="stop" if "STOP" in r.msg else reason)
                trades.append(cur)
            elif r.tag == "TRADE" and trades and trades[-1]["sym"] == sym and "net_pnl" not in trades[-1]:
                mm = re.search(r"pnl " + NUM + r" net " + NUM, r.msg)
                if mm:
                    trades[-1]["net_pnl"] = float(mm.group(2))
        for cur in opn:
            cur.update(exit=np.nan, exit_time=pd.NaT, how="open")
            trades.append(cur)
    parse_logs.flags = flags
    return ev, pd.DataFrame(trades)


def price_data(bsym, start, end):
    hist = os.path.join(ROOT, "data", "crypto", f"{bsym}_5m.parquet")
    df = pd.read_parquet(hist) if os.path.exists(hist) else pd.DataFrame()
    last = df.index.max() if len(df) else pd.Timestamp(start, tz="UTC")
    need_from = max(pd.Timestamp(start, tz="UTC"), last + pd.Timedelta(minutes=5)) if len(df) else pd.Timestamp(start, tz="UTC")
    if need_from < pd.Timestamp(end, tz="UTC"):
        print(f"  {bsym}: daily files {need_from.date()} .. {pd.Timestamp(end).date()} (cached after first download)")
        extra = FB.fetch_daily(bsym, "5m", need_from.normalize().tz_localize(None), pd.Timestamp(end))
        if len(extra):
            df = pd.concat([df, extra]); df = df[~df.index.duplicated()].sort_index()
    return df[(df.index >= pd.Timestamp(start, tz="UTC")) & (df.index < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1))]


def expected(sym, start, end):
    m = load_bot(sym)
    df = price_data(SYMS[sym], pd.Timestamp(start) - pd.Timedelta(days=60), end)
    if df.empty:
        return m, pd.DataFrame(), pd.DataFrame()
    d = df.copy(); d.index = d.index.tz_localize(None)
    cer = bt.Cerebro(stdstats=False)
    cer.adddata(bt.feeds.PandasData(dataname=d, timeframe=bt.TimeFrame.Minutes, compression=5), name=sym)
    cer.broker.setcash(m.CONFIG["ACCOUNT_START"]); cer.broker.setcommission(commission=COST_SIDE)
    cer.addstrategy(m.PDBStrategy, cfg=dict(VERBOSE=True, DATA_UTC_OFFSET_HOURS=0.0))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        st = cer.run()[0]
    rows = list(st.trades)
    if st.open_trade is not None:
        ot = dict(st.open_trade); ot.update(exit=np.nan, how="open", exit_time=pd.NaT, R=np.nan)
        rows.append(ot)
    t = pd.DataFrame(rows)
    if len(t):
        t["sym"] = sym
        t["entry_time"] = pd.to_datetime(t.entry_time); t["exit_time"] = pd.to_datetime(t.exit_time)
    levels = []
    for ln in buf.getvalue().splitlines():
        mm = LINE.match(ln)
        if mm and mm.group(3) == "ORDER":
            m2 = re.search(r"stop-entry " + NUM, mm.group(4))
            if m2:
                ts = pd.Timestamp(mm.group(2))
                levels.append(dict(sym=sym, day=gday(m, ts.tz_localize("UTC")), exp_level=float(m2.group(1))))
    return m, t, pd.DataFrame(levels)


def read_history(path):
    h = pd.read_csv(path)
    low = {c: re.sub(r"[^a-z]", "", c.lower()) for c in h.columns}
    pick = lambda *names: next((c for c, k in low.items() if any(n == k or n in k for n in names)), None)
    cols = dict(sym=pick("symbol", "instrument"), side=pick("side", "type", "direction"),
                open_t=pick("opentime", "openingtime", "opendate", "time"), close_t=pick("closetime", "closingtime", "closedate"),
                pnl=pick("netprofit", "netpnl", "profit", "pnl", "realized"), qty=pick("qty", "volume", "lots", "amount", "size"))
    out = pd.DataFrame({k: h[c] for k, c in cols.items() if c})
    if "sym" in out:
        out["sym"] = out.sym.astype(str).str.upper().str.replace(r"[^A-Z]", "", regex=True)
    if "pnl" in out:
        out["pnl"] = pd.to_numeric(out.pnl.astype(str).str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")
    return out, cols


# --------------------------------------------------------------------- main --
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True); ap.add_argument("--from", dest="start", required=True)
    ap.add_argument("--to", dest="end", default=(pd.Timestamp.utcnow() - pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
    ap.add_argument("--history"); ap.add_argument("--offset-hours", type=float, default=0.0)
    ap.add_argument("--symbols", default=",".join(SYMS))
    a = ap.parse_args()
    start, end = pd.Timestamp(a.start), pd.Timestamp(a.end)
    syms = [s for s in a.symbols.split(",") if s]
    out_lines, crit, warn = [], [], []
    P = lambda s="": (print(s), out_lines.append(s))

    ev, live = parse_logs(a.logs, a.offset_hours)
    P(f"# Forward test {start.date()} .. {end.date()}")
    P(f"log lines read: {len(ev)} | live trades rebuilt from logs: {len(live)}")
    mods, exp, lv = {}, [], []
    for s in syms:
        m, t, levels = expected(s, start, end)
        mods[s] = m
        if len(t):
            exp.append(t)
        if len(levels):
            lv.append(levels)
    exp = pd.concat(exp) if exp else pd.DataFrame(columns=["sym", "day", "side", "entry", "stop", "exit", "how", "R"])
    m0 = mods[syms[0]]
    if len(live):
        live["day"] = [gday(mods.get(r.sym, m0), r.entry_time.tz_localize("UTC")) for r in live.itertuples()]
        live["R"] = live.side * (live.exit - live.entry) / (live.entry - live.stop).abs()
    exp["day"] = pd.to_datetime(exp["day"])
    first = {}
    if len(ev):
        for sym_, g in ev[ev.tag == "ORDER"].groupby("sym"):
            first[sym_] = gday(mods.get(sym_, m0), g.t.min().tz_localize("UTC"))
    def win(df):
        if not len(df):
            return df
        lo_ = df.sym.map(lambda x: max(start, first.get(x, start)))
        return df[(df.day >= lo_) & (df.day <= end)]
    live, exp = win(live), win(exp)
    for sym_ in syms:
        if sym_ in first and first[sym_] > start:
            P(f"note: {sym_} placed its first order on {first[sym_].date()} (warm-up); compared from then")
        elif sym_ not in first:
            warn.append(f"{sym_}: no ORDER lines in the logs (bot not running, still warming up, or logs missing)")

    # ---- match
    key = ["sym", "day"]
    mt = exp.merge(live, on=key, how="outer", suffixes=("_exp", "_live"), indicator=True)
    both = mt[mt._merge == "both"].copy()
    missed = mt[mt._merge == "left_only"]; extra = mt[mt._merge == "right_only"]
    n_exp = len(exp)
    n_matched = both[key].drop_duplicates().shape[0]
    match_rate = n_matched / n_exp if n_exp else np.nan
    extra_rate = len(extra) / max(len(live), 1)
    if len(both):
        both["entry_slip_bp"] = both.side_live * (both.entry_live - both.entry_exp) / both.entry_exp * 1e4
        both["exit_slip_bp"] = -both.side_live * (both.exit_live - both.exit_exp) / both.exit_exp * 1e4
        both["same_side"] = both.side_exp == both.side_live
        both["same_exit"] = (both.how_exp == "stop") == (both.how_live == "stop")
        both["dR"] = both.R_live - both.R_exp
    P("\n## Trades: live vs expected")
    P(f"expected {n_exp} | live {len(live)} | matched {n_matched} ({match_rate:.0%}) | missed {len(missed)} | extra {len(extra)}")
    if len(both):
        P(f"same direction {both.same_side.mean():.0%} | same exit type {both.same_exit.mean():.0%}")
        P(f"entry slippage bp (+ = worse than backtest): median {both.entry_slip_bp.median():.1f}, mean {both.entry_slip_bp.mean():.1f}, worst {both.entry_slip_bp.max():.1f}")
        if both.entry_slip_bp.abs().max() > 100:
            warn.append("a matched trade's entry is >1% away from the backtest: different feed, wrong instrument, or a manual trade")
        P(f"exit slippage bp  (+ = worse): median {both.exit_slip_bp.median():.1f}, mean {both.exit_slip_bp.mean():.1f}")
        P(f"R per trade: live {both.R_live.mean():+.3f} vs expected {both.R_exp.mean():+.3f} (diff {both.dR.mean():+.3f})")
        P(f"backtest assumes {COST_SIDE*1e4:.0f} bp per side; live entry+exit adds {both.entry_slip_bp.mean() + both.exit_slip_bp.mean():.1f} bp vs Binance")
    for s in syms:
        e_, l_ = exp[exp.sym == s], live[live.sym == s] if len(live) else live
        b_ = both[both.sym == s] if len(both) else both
        sl = f", median entry slip {b_.entry_slip_bp.median():.1f} bp" if len(b_) else ""
        P(f"  {s}: expected {len(e_)}, live {len(l_)}, expected R {e_.R.sum():+.1f}, live R {l_.R.sum() if len(l_) else 0:+.1f}{sl}")
    if len(missed):
        P("missed (expected but not taken): " + ", ".join(f"{r.sym} {r.day.date()}" for r in missed.itertuples()))
    if len(extra):
        P("extra (taken but not expected): " + ", ".join(f"{r.sym} {r.day.date()}" for r in extra.itertuples()))

    # ---- breakout levels vs Binance
    lv = pd.concat(lv) if lv else pd.DataFrame()
    if len(lv) and len(ev):
        lo = ev[ev.tag == "ORDER"].copy()
        lo["live_level"] = lo.msg.str.extract(r"stop-entry " + NUM).astype(float)[0]
        lo["day"] = [gday(mods.get(r.sym, m0), r.t.tz_localize("UTC")) for r in lo.itertuples()]
        cmp_ = lo.merge(lv, on=["sym", "day"])
        cmp_ = cmp_[(cmp_.day >= start) & (cmp_.day <= end)]
        if len(cmp_):
            gap = ((cmp_.live_level - cmp_.exp_level).abs() / cmp_.exp_level * 1e4)
            P(f"\n## Breakout levels vs Binance: median gap {gap.median():.1f} bp, worst {gap.max():.1f} bp over {len(cmp_)} orders")
            if gap.median() > CRIT["level_gap_bp"]:
                crit.append(f"breakout levels differ from Binance by {gap.median():.0f} bp median: check DATA_UTC_OFFSET_HOURS / BAR_TIME_IS_OPEN")

    # ---- safety checks
    P("\n## Safety checks")
    for f_ in getattr(parse_logs, "flags", []):
        crit.append(f_)
    if len(live):
        for s, g in live.groupby("sym"):
            g = g.sort_values("entry_time")
            ends = g.exit_time.fillna(pd.Timestamp.max)
            ov = (g.entry_time.shift(-1) < ends) & (g.side.shift(-1) != g.side)
            if ov.any():
                crit.append(f"{s}: overlapping opposite positions (HEDGING) at {g.entry_time[ov].tolist()}")
        cs = {s: mods[s].CONFIG["CONTRACT_SIZE"] for s in mods}
        live["risk_usd"] = (live.entry - live.stop).abs() * live["size"] * live.sym.map(cs).fillna(1.0)
        pts = sorted([(r.entry_time, r.risk_usd) for r in live.itertuples()] +
                     [(r.exit_time, -r.risk_usd) for r in live.itertuples() if pd.notna(r.exit_time)])
        cur = peak = 0.0
        for _, v in pts:
            cur += v; peak = max(peak, cur)
        start_bal = m0.CONFIG["ACCOUNT_START"]
        P(f"max combined open risk: ${peak:.0f} ({peak/start_bal:.2%} of start); Goat Guard trigger ${0.02*start_bal:.0f}")
        if peak >= 0.02 * start_bal:
            crit.append("combined open risk reached the Goat Guard level")
        elif peak >= 0.015 * start_bal:
            warn.append("combined open risk above 1.5% of start")
        if "net_pnl" in live:
            dly = live.dropna(subset=["exit_time"]).assign(d=lambda x: [gday(mods.get(r.sym, m0), r.exit_time.tz_localize("UTC")) for r in x.itertuples()]).groupby("d").net_pnl.sum()
            P(f"realized P&L (bot log): ${live.net_pnl.sum():+.0f} | worst day ${dly.min():+.0f} | profitable payout days (>= ${0.005*start_bal:.0f}): {(dly >= 0.005*start_bal).sum()}")
            if dly.min() <= -0.025 * start_bal:
                warn.append(f"a day lost {dly.min():.0f} (beyond the bot's 2.5% hard stop)")
        quick = live[(live.exit_time - live.entry_time) < pd.Timedelta(seconds=120)]
        if len(quick):
            warn.append(f"{len(quick)} trade(s) closed within 120 s (funded: profit removed)")
        last = live.entry_time.max()
        idle = (end - last.normalize()).days
        P(f"last entry {last} ({idle} days before the end of the period)")
        if idle >= 21:
            warn.append(f"no new trade for {idle} days (GFT breaches at 30)")
    for tag in ("ERROR", "ALERT", "GUARD"):
        x = ev[ev.tag == tag] if len(ev) else ev
        if len(x):
            P(f"{tag} lines: {len(x)}"); [P(f"  {r.sym} {r.t} {r.msg}") for r in x.head(10).itertuples()]
            (crit if tag == "ERROR" else warn).append(f"{len(x)} {tag} line(s) in the logs") if tag != "GUARD" else None

    # ---- broker history reconciliation
    if a.history:
        h, cols = read_history(a.history)
        P(f"\n## TradeLocker history ({a.history}) columns used: {cols}")
        if "pnl" in h:
            P(f"positions {len(h)} | net P&L ${h.pnl.sum():+.2f}")
        if "sym" in h:
            for s in syms:
                n_h = (h.sym == s).sum(); n_l = (live.sym == s).sum() if len(live) else 0
                P(f"  {s}: broker {n_h} vs bot log {n_l}")
                if n_h != n_l:
                    warn.append(f"{s}: broker shows {n_h} positions, bot log {n_l}; manual trade, another bot, or a missing log")
            other = sorted(set(h.sym) - set(syms))
            if other:
                warn.append(f"positions on other symbols in the account: {other}")

    # ---- verdict
    P("\n## Verdict")
    checks = []
    if n_exp:
        checks.append((f"matched >= {CRIT['match_rate']:.0%} of expected trades", match_rate >= CRIT["match_rate"]))
    checks.append((f"extra trades <= {CRIT['extra_rate']:.0%}", extra_rate <= CRIT["extra_rate"]))
    if len(both):
        checks.append((f"median entry slippage <= {CRIT['median_entry_slip_bp']} bp", both.entry_slip_bp.median() <= CRIT["median_entry_slip_bp"]))
        checks.append(("direction agrees on every matched trade", bool(both.same_side.all())))
    checks.append(("no critical findings", not crit))
    for c, ok in checks:
        P(f"- [{'x' if ok else ' '}] {c}")
    for c in crit:
        P(f"- CRITICAL: {c}")
    for w in warn:
        P(f"- warning: {w}")
    P("\nGO-LIVE READY" if all(ok for _, ok in checks) and (end - start).days >= 13 else
      "\nNOT READY (keep testing / fix the items above)" + (" -- period shorter than 2 weeks" if (end - start).days < 13 else ""))

    od = os.path.join(ROOT, "reports", "forward"); os.makedirs(od, exist_ok=True)
    open(os.path.join(od, f"{end.date()}_report.md"), "w").write("\n".join(out_lines) + "\n")
    mt.drop(columns=["_merge"]).assign(status=mt._merge.map({"both": "matched", "left_only": "missed", "right_only": "extra"})) \
        .to_csv(os.path.join(od, f"{end.date()}_trades.csv"), index=False)
    print(f"\nsaved reports/forward/{end.date()}_report.md and _trades.csv")


if __name__ == "__main__":
    main()
