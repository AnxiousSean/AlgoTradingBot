# RUNBOOK — PDB breakout bots on TradeLocker Studio (GFT 2-Step GOAT, $5,000)

Files: `tradelocker_bot_BTCUSD.py`, `…_ETHUSD.py`, `…_SOLUSD.py`, `…_XRPUSD.py`, one bot per coin.
They are generated from `bot/pdb_bot.py` by `tools/make_studio_bots.py`. Edit the source
file, regenerate, and commit, so your git history stays the proof that you wrote the bot.

> **Status: not ready for the real evaluation yet.** Three things are still open:
> 1. The Phase 0 probe results (timezone, size units, brackets, what getvalue() returns).
> 2. The instrument settings (contract size, lot step, minimum lot) for each coin.
> 3. A 2–4 week demo forward test.
> Until those are done, use DEMO only.

## 1. Before the first run: settings that depend on the probe
Open the file and edit the `CONFIG` block at the top. Change nothing below it.

| Setting | Set from | Default |
|---|---|---|
| `DATA_UTC_OFFSET_HOURS` | probe "week_open_bar_times": Sun 21:00/22:00 → 0; Mon 00:00 → +2 / +3 (server time) | 0 |
| `BAR_TIME_IS_OPEN` | probe bar timestamps | True |
| `CONTRACT_SIZE`, `LOT_STEP`, `MIN_LOT` | TradeLocker → instrument info for each coin (units per 1 lot) | 1 / 0.01 / 0.01 |
| `USE_BRACKET` | probe: did buy_bracket/sell_bracket work? If not, set False | True |
| `ACCOUNT_START` | probe: getvalue() at the start (5000 = account; otherwise the bot's "margin" setting) | 5000 |
| `LEVERAGE` | GFT crypto 1:2 | 2 |

**BTC warning:** if the minimum BTC lot is 0.01 BTC, one minimum lot risks about $26 at a
typical stop, more than the $15 budget at 0.3%. The BTC bot then skips most days
("sizing: min lot" in the log). That's safe. The other three coins carry the portfolio
(3-coin results: PF 1.31, P(pass both) ≈ 63% at 0.3%).

## 2. Backtest in Studio
1. TradeLocker desktop → **Studio** → new strategy → clear the code pane → paste the whole file.
2. **Backtest**: instrument = the coin in the file name, resolution **5 minutes** (the research
   resolution; 15 m also works but run a parity check first), margin **5000**.
3. **Start date at least 45 days before the period you want to judge.** The bot needs
   30 completed days to build its daily ATR and EMA20 before it trades.
4. Compare with the local run of the same coin and dates:
   ```bash
   .venv/bin/python tools/run_bot_local.py ETHUSDT --from 2026-06-01 --to 2026-10-31 --quiet
   ```
   Trade count and win rate should be within about 10%. If not, check the timezone settings first.

## 3. Launch (demo first)
1. Open one Studio tab per coin, paste its file, and press **Launch**: instrument = that coin,
   resolution 5 m, margin as decided above.
2. Run the TradeLocker desktop app on **your own Windows computer** (not the VM, no VPN, no VPS).
   GFT bans VPS/VPN/hosting.
3. Never run two bots on the same coin. That could put a long and a short on at once,
   which GFT treats as hedging (immediate ban).
4. Check whether Studio preloads history on launch. If the log shows no `ORDER` line
   within 1–2 days, it doesn't: tell me, and I'll add a seed option for the daily values.

## 4. Every week (Sunday)
1. Open ForexFactory's calendar and filter **High impact (red folder)**.
2. Convert each release time to **UTC** and add it to `NEWS_BLACKOUT_UTC` in every bot:
   ```python
   NEWS_BLACKOUT_UTC=["2026-12-11 13:30", "2026-12-17 19:00"],
   ```
3. Re-paste and relaunch each bot (restart while flat if possible, e.g. Sunday).
   The bot won't open a trade from 15 min before to 15 min after each release. A pending
   entry is cancelled and re-placed afterwards only if price hasn't crossed the level yet.

## 5. Phase changes
| When | Change in every bot |
|---|---|
| Phase 1 | `PHASE_TARGET_PCT=8.0` |
| Phase 1 passed (the bot logs `ALERT ... TARGET reached` and goes flat) | wait for GFT to issue the Phase 2 account, then `PHASE_TARGET_PCT=6.0`, `ACCOUNT_START` = new start |
| Funded | `PHASE_TARGET_PCT=0`. Keep `RISK_PCT` ≤ 0.3 with 4 coins: combined open loss must stay below Goat Guard's 2% floating-loss trigger (4 × 0.3% = 1.2%) |
| You bought the 1% floating-loss add-on | `RISK_PCT=0.2` and at most 4 bots (4 × 0.2% = 0.8% < 1%) |

Profitable days: GFT needs 3 days with ≥ +0.5% ($25) realized. The bot doesn't force them;
with this strategy they come naturally long before the 8% target.

## 6. When a guard triggers (search the log for `GUARD` / `ALERT`)
| Message | What the bot did | What you do |
|---|---|---|
| `DAILY SOFT` (−1.5% on the day) | no new entries until 17:00 NY | nothing |
| `DAILY HARD` (−2.5%) | closed everything, waits for reset | check the other bots also stopped; GFT's limit is 4% for the whole account |
| `TRADING HALTED: DRAWDOWN` (−6% from peak balance) | flat, stops for good | stop all bots; review with me before restarting. (Report: this rule costs ~12 points of pass probability. You may choose to replace it with deeper risk scaling.) |
| `TRADING HALTED: FLOOR` (equity ≤ $4,650) | flat, stops for good | stop everything. GFT's hard floor is $4,500 |
| `TRADING HALTED: TARGET reached` | flat, stops | request the next phase in the GFT dashboard |
| `no trade for N days` | warning only (per bot) | make sure the ACCOUNT trades at least every 30 days |
| `ERROR refusing opposite position` | blocked a hedge | stop the bots and send me the log |

**Important limit:** each bot only sees its own trades. Every bot uses buffers well below
GFT's limits (2.5% vs 4% daily, 7% vs 10% total), but you're the one who sees the whole account.
Check the account equity once a day.

## 7. Research reproduction (local, Linux)
```bash
python3 -m venv .venv && .venv/bin/pip install backtrader pandas pyarrow numpy
for s in BTCUSDT ETHUSDT SOLUSDT XRPUSDT; do .venv/bin/python -I tools/fetch_binance.py $s 5m 2019-01 2026-10; done
.venv/bin/python research/run_breakout_grid.py      # hold/stop/trend grid (choose on IS)
.venv/bin/python research/walkforward_pdb.py        # walk-forward
.venv/bin/python research/run_prop.py               # GFT challenge simulator + Monte Carlo
.venv/bin/python research/make_report.py            # reports/pdb_report.html
.venv/bin/python tools/parity_bot_vs_research.py ETHUSDT
```
