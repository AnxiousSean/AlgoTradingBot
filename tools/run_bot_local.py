"""Run bot/pdb_bot.py in local Backtrader on Binance 5m data.

Usage: python tools/run_bot_local.py SYMBOL [--parity] [--from 2024-01-01] [--to ...] [--quiet]
  --parity : PropGuard limits disabled, so trades can be compared 1:1 with research/breakout.py
Cost model = research: 0.03%/side as a percentage commission. Spot units (CONTRACT_SIZE=1).
"""
import sys, os, argparse, importlib.util, time
import backtrader as bt, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def load_bot(path=os.path.join(ROOT, "bot", "pdb_bot.py")):
    spec = importlib.util.spec_from_file_location("pdb_bot", path)
    m = importlib.util.module_from_spec(spec); sys.modules["pdb_bot"] = m; spec.loader.exec_module(m)
    return m


def run(sym, parity=False, start=None, end=None, quiet=True, cfg_extra=None, cost=0.0003, cash=5000.0):
    bot = load_bot()
    df = pd.read_parquet(os.path.join(ROOT, "data", "crypto", f"{sym}_5m.parquet"))
    if start: df = df[df.index >= pd.Timestamp(start, tz="UTC")]
    if end: df = df[df.index < pd.Timestamp(end, tz="UTC")]
    df.index = df.index.tz_localize(None)
    cer = bt.Cerebro(stdstats=False)
    cer.adddata(bt.feeds.PandasData(dataname=df, timeframe=bt.TimeFrame.Minutes, compression=5), name=sym)
    cer.broker.setcash(cash)
    cer.broker.setcommission(commission=cost)          # percentage of value, both sides
    cfg = dict(SYMBOL=sym, CONTRACT_SIZE=1.0, LOT_STEP=1e-6, MIN_LOT=1e-6, VERBOSE=not quiet,
               ACCOUNT_START=cash)
    if parity:
        cfg.update(PHASE_TARGET_PCT=0, DAILY_SOFT_PCT=1e9, DAILY_HARD_PCT=1e9, FLOOR_PCT=1e9,
                   DD_STEPS=(), DD_HALT_PCT=1e9, MAX_MARGIN_PCT=1e9, LEVERAGE=1e9, WARMUP_DAYS=15)
    cfg.update(cfg_extra or {})
    cer.addstrategy(bot.PDBStrategy, cfg=cfg)
    t0 = time.time()
    st = cer.run()[0]
    return st, cer, time.time() - t0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("sym"); ap.add_argument("--parity", action="store_true")
    ap.add_argument("--from", dest="start"); ap.add_argument("--to", dest="end")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    st, cer, secs = run(a.sym, a.parity, a.start, a.end, a.quiet)
    t = pd.DataFrame(st.trades)
    print(f"{a.sym}: {len(t)} trades in {secs:.0f}s, final value {cer.broker.getvalue():.2f}")
    if len(t):
        print(f"  win rate {(t.R > 0).mean():.3f}  PF {t.R[t.R > 0].sum() / -t.R[t.R < 0].sum():.3f}  avgR(gross) {t.R.mean():.3f}")
