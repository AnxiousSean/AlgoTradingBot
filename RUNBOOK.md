# RUNBOOK — PDB breakout bots on TradeLocker Studio (GFT **funded $25,000** account — see ACCOUNT.md)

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
| `ACCOUNT_START` | probe: getvalue() at the start (25000 = account; otherwise the bot's "margin" setting) | 25000 |
| `LEVERAGE` | GFT crypto 1:2 | 2 |

**BTC on $25k:** at 0.3% risk ($75), a 0.01-BTC lot risks ~$26, so BTC trades normally
(lots round down, so a typical BTC trade risks ~$61).

## 2. Backtest in Studio
1. TradeLocker desktop → **Studio** → new strategy → clear the code pane → paste the whole file.
2. **Backtest**: instrument = the coin in the file name, resolution **5 minutes** (the research
   resolution; 15 m also works but run a parity check first), margin **25000**.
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

## 5. Account settings (you are FUNDED, $25,000)
| Situation | Setting in every bot |
|---|---|
| Funded (current) | `ACCOUNT_START=25000`, `PHASE_TARGET_PCT=0`, `RISK_PCT=0.3`, `FLOATING_LOSS_CAP_PCT=0.45` |
| Never raise risk above 0.45% with 4 bots | 4 × 1.04R worst trade × risk must stay < 2% (Goat Guard) |
| Account has the 1% floating-loss add-on | `RISK_PCT=0.2`, `FLOATING_LOSS_CAP_PCT=0.22` |
| A future evaluation (new account) | `PHASE_TARGET_PCT=8` then `6`, `ACCOUNT_START` = that account's size |

Payout days: GFT counts a day with ≥ $125 realized (0.5% of $25k). At 0.3% risk expect about
2 per month, so a payout cycle takes ~1.5–2 months. Never chase payout days with bigger size.
That would be the martingale-style behaviour GFT bans, and it risks Goat Guard.

## 6. When a guard triggers (search the log for `GUARD` / `ALERT`)
| Message | What the bot did | What you do |
|---|---|---|
| `DAILY SOFT` (−1.5% on the day) | no new entries until 17:00 NY | nothing |
| `DAILY HARD` (−2.5%) | closed everything, waits for reset | check the other bots also stopped; GFT's limit is 4% for the whole account |
| `sizing ... (scale 0.75/0.50/0.25)` in ORDER lines | drawdown from peak balance −2/−4/−6%: risk cut automatically (no halt) | nothing; it scales back up as the balance makes new highs. If you see scale 0.25 for weeks, send me the logs |
| `TRADING HALTED: FLOOR` (equity ≤ $23,250) | flat, stops for good | stop everything. GFT's hard floor is $22,500 |
| `FLOATING LOSS ... Goat Guard backstop` | closed this bot's position | check all bots' open P&L; combined must stay < $500 |
| `no trade for N days` | warning only (per bot) | make sure the ACCOUNT trades at least every 30 days |
| `ERROR refusing opposite position` | blocked a hedge | stop the bots and send me the log |

**Important limit:** each bot only sees its own trades. Every bot uses buffers well below
GFT's limits (2.5% vs 4% daily, 7% vs 10% total), but you're the one who sees the whole account.
Check the account equity once a day.

## 7. Demo forward test
See `DEMO_CHECKLIST.md` (daily and weekly checklist, go-live criteria) and
`tools/forward_compare.py` (live logs vs backtest expectations).

## 8. Research reproduction (local, Linux)
```bash
python3 -m venv .venv && .venv/bin/pip install backtrader pandas pyarrow numpy
for s in BTCUSDT ETHUSDT SOLUSDT XRPUSDT; do .venv/bin/python -I tools/fetch_binance.py $s 5m 2019-01 2026-10; done
.venv/bin/python research/run_breakout_grid.py      # hold/stop/trend grid (choose on IS)
.venv/bin/python research/walkforward_pdb.py        # walk-forward
.venv/bin/python research/run_prop.py               # GFT challenge simulator + Monte Carlo
.venv/bin/python research/make_report.py            # reports/pdb_report.html
.venv/bin/python tools/parity_bot_vs_research.py ETHUSDT
```
