"""Generate tradelocker_bot_<SYMBOL>.py (single-file Studio bots) from bot/pdb_bot.py.
Only the instrument block of CONFIG changes. VERIFY contract size / lot step / min lot in
TradeLocker (instrument info) before launching."""
import os, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = open(os.path.join(ROOT, "bot", "pdb_bot.py")).read()
BOTS = {  # TradeLocker symbol: (contract size, lot step, min lot)  -- VERIFY on GFT TradeLocker
    "BTCUSD": (1.0, 0.01, 0.01),
    "ETHUSD": (1.0, 0.01, 0.01),
    "SOLUSD": (1.0, 0.01, 0.01),
    "XRPUSD": (1.0, 0.01, 0.01),
}
for sym, (cs, step, mn) in BOTS.items():
    s = SRC
    s = re.sub(r'SYMBOL="[^"]*",', f'SYMBOL="{sym}",', s, count=1)
    s = re.sub(r"CONTRACT_SIZE=[0-9.]+,", f"CONTRACT_SIZE={cs},", s, count=1)
    s = re.sub(r"LOT_STEP=[0-9.e-]+,", f"LOT_STEP={step},", s, count=1)
    s = re.sub(r"MIN_LOT=[0-9.e-]+,", f"MIN_LOT={mn},", s, count=1)
    s = s.replace('PDB -- Previous-Day Breakout bot', f'PDB -- Previous-Day Breakout bot for {sym}', 1)
    s = s.replace("    # ---- 1. instrument ----", "    # ---- 1. instrument (VERIFY these in TradeLocker instrument info) ----", 1)
    p = os.path.join(ROOT, f"tradelocker_bot_{sym}.py")
    open(p, "w").write(s); print("wrote", os.path.relpath(p, ROOT))
