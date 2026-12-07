# Demo forward test: checklist (2–4 weeks before the funded account)

Goal: prove the four Studio bots do on a live feed what the backtest says they should.
The comparison script does the arithmetic. This checklist makes sure there's clean data to feed it.

## 0. One-time setup (day 0)
- [ ] Studio probe done and `PLATFORM_NOTES.md` filled in. CONFIG set from it: `DATA_UTC_OFFSET_HOURS`,
      `BAR_TIME_IS_OPEN`, `USE_BRACKET`, and `CONTRACT_SIZE` / `LOT_STEP` / `MIN_LOT` per coin.
- [ ] TradeLocker **demo** account of **$25,000**, crypto leverage 1:2 if you can choose it (same as funded).
- [ ] Every `tradelocker_bot_*.py` has `ACCOUNT_START=25000`, `PHASE_TARGET_PCT=0`, `RISK_PCT=0.3`,
      `WEEKEND_MODE="trade"`. **Don't change anything else during the test.**
- [ ] TradeLocker desktop app on your **Windows host**, with sleep/hibernate off and no VPN.
- [ ] Launch four bots (BTCUSD, ETHUSD, SOLUSD, XRPUSD), resolution **5 m**, margin **25000**.
      Write down the launch time: _______________
- [ ] Create the folder `logs/` in the project (git ignores it). Logs go there daily.
- [ ] If no `ORDER` line appears within 2 days, Studio isn't preloading history (30-day warm-up).
      Tell me, and I'll add seed values so the bots can start immediately.

## 1. Daily, about 10 minutes, just after the 5:00 PM New York reset (~5:15 PM NY)
- [ ] App open, four bots shown as running.
- [ ] Copy each bot's log since yesterday into `logs/YYYY-MM-DD_<COIN>.txt`. Select all, copy, paste.
      Overlapping or repeated lines are fine; the script removes duplicates.
- [ ] Search today's logs for **ERROR**, **ALERT**, **GUARD**. Any ERROR → stop that bot and send me the log.
- [ ] Positions tab: **at most one position per coin**, never a long and a short on the same coin.
- [ ] Each open position has its **stop-loss order** at the price in the bot's `ORDER ... stop` line.
- [ ] Pending orders: at most one stop-entry per coin, and none after 12:00 NY (the bot cancels them).
- [ ] Combined open loss right now is **under $500** (Goat Guard on the funded account). Normal is under ~$300.
- [ ] Today's closed P&L is better than **−$625** (the bot's 2.5% daily hard stop).
- [ ] Fill one row in `logs/journal.csv` (template: `DEMO_JOURNAL_TEMPLATE.csv`).

## 2. Weekly (Sunday)
- [ ] Update `NEWS_BLACKOUT_UTC` in all four files (RUNBOOK §4). Relaunch while flat if possible.
- [ ] Export the account's trade/position history from TradeLocker as CSV → `logs/history_<date>.csv`.
- [ ] Run the comparison from the launch date:
      ```bash
      .venv/bin/python tools/forward_compare.py --logs logs/ --from <launch date> --history logs/history_<date>.csv
      ```
- [ ] Read the **Verdict** block. Send me `reports/forward/<date>_report.md` if anything is unchecked,
      CRITICAL or a warning you can't explain.

## 3. Once during the test: restart drill
- [ ] While one bot holds a position, stop it and relaunch it.
      Expect: `ALERT found an open position ... after a restart: will time-exit today`.
- [ ] Check by hand that the position's stop-loss order is still on the broker side.
- [ ] Check it closes at 16:55 NY that day.

## 4. Go-live criteria (all must hold after ≥ 2 weeks; 4 weeks preferred)
| # | Criterion | Where to see it |
|---|---|---|
| 1 | Script verdict **GO-LIVE READY** over the whole test | `forward_compare.py` |
| 2 | ≥ 90% of expected trades taken, ≤ 10% extra trades | Trades section |
| 3 | Median entry slippage ≤ 5 bp vs Binance (backtest assumes 3 bp/side) | Trades section, per coin |
| 4 | Breakout levels within 15 bp of Binance (else timezone or feed problem) | Breakout levels section |
| 5 | Zero hedging / second-position findings; zero unexplained ERROR lines | Safety checks |
| 6 | Combined open risk never ≥ $500 | Safety checks |
| 7 | Broker history matches the bot logs (no unknown trades) | TradeLocker history section |
| 8 | Ran through at least 2 weekends and 10 daily resets without a missed day | journal |
| 9 | Restart drill passed | §3 |

Don't judge by profit: 2–4 weeks is about 30–60 trades, far too few to tell an edge from luck.
The test is about **behaviour**: same trades, same prices, same exits, no rule breaks.

## 5. If something's off
| Symptom | Most likely cause | Fix |
|---|---|---|
| Many *missed* trades on one coin | bot stopped, log not saved, or min-lot skip | check the bot is running; look for `SKIP sizing` |
| Many *extra* trades | manual trades, or a second bot on the same coin | never run two bots per coin |
| Levels off by > 15 bp, or trades a day early/late | wrong `DATA_UTC_OFFSET_HOURS` / `BAR_TIME_IS_OPEN` | redo from the probe results |
| Entry slippage > 5 bp | wide spreads on GFT's crypto feed | send me the numbers; costs get re-tested |
| `ALERT found an open position` without a restart | a manual trade on that coin | close it by hand; don't trade those coins manually |

## 6. Moving to the funded account
Use the same files and CONFIG. Launch on the funded account at a quiet time (weekday morning NY).
Stop the demo bots first, so you never run two copies per coin on the same login.
Keep the daily checklist going.
