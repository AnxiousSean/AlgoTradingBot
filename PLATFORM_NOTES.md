# PLATFORM_NOTES — TradeLocker Studio

Status: **Phase 0 complete (2026-12-07).** Probes: EURUSD H1 (v2), USDJPY H1 and EURGBP M15 (v3). Items that only a live/demo run can answer are listed in §5.
Items marked ❓ are unknown until `probe_bot.py` has been run in Studio on **EURUSD H1**
and its log pasted back. Every later design decision must respect what is recorded here.
The probe was never run in Studio during the earlier crypto work, so nothing in §2 is
confirmed yet; the (now archived) crypto bots relied on the assumptions in §5.

## 0. How to run the probe (backtest only, never Launch)

1. Open the TradeLocker **desktop app** on the Windows host (not the Kali VM, no VPN),
   log in to a **demo** account if Studio offers one, else the GFT account. Open **Studio**.
2. Create a new strategy, delete the template code, paste **all** of `probe_bot.py`, save
   as `probe`. If Studio reports a code-check error, note its exact text, set
   `RUN_IMPORT_TESTS = False` near the top, and save again.
3. Backtest settings: instrument **EURUSD**, resolution **1 hour**, start **2024-01-01**,
   end **2024-06-30** (≥ 3 months: fewer bars than EMA200's warm-up crash Backtrader),
   margin/initial balance **25000** (the funded account size).
4. Run the backtest. Open the log/console panel. Copy **every line containing `PROBE|`**
   (at least everything from `PROBE SUMMARY` to `END SUMMARY`, plus `DATA`, `DATA_EXTRA`,
   `BROKER_*`, `COMMINFO_EXTRA`, `DAY`, `HOLD`, `ORDER`, `GAP`, `STEP_ERR`) into a text file
   `probe_log_EURUSD_H1.txt` and send it.
5. Repeat once with resolution **15 minutes** (start 2024-03-01, end 2024-04-30) and once
   on **USDJPY H1** (pip size 0.01). Save as `probe_log_EURUSD_M15.txt` / `probe_log_USDJPY_H1.txt`.
6. Also send: the ROI / win % / drawdown Studio shows, a screenshot of the backtest
   settings dialog, and anything Studio printed that does **not** start with `PROBE|`
   (errors, warnings).
7. If the run fails before any `PROBE|SUMMARY` line, send the error text and the last
   `PROBE|` line you saw. Next attempt: set `RUN_ORDER_TESTS = False`.

Local reference run (what stock Backtrader prints): `.venv/bin/python tools/run_probe_local.py lots`
(or `units`).

## 1. What the official docs say (checked 2026-11-26)

| Topic | Finding | Source |
|---|---|---|
| Language/engine | Python + Backtrader (`import backtrader as bt`, `class X(bt.Strategy)`) | tradelocker.com/how-to/use-a-bot-sizer/ |
| Where Studio runs | "currently only available on our desktop app and **demo environment**" | tradelocker.com/how-to/studio-guide/ |
| Backtest inputs | margin, instrument, resolution, start date, end date | studio-guide |
| Launch inputs | margin, instrument, resolution | studio-guide |
| Order size | Docs speak of `lot_size` / `sizer_lots: 0.27` → size is probably **lots** | use-a-bot-sizer |
| Built-in sizers | FixedLotSizer, FixedCashSizer, AssignedMarginPercentSizer, custom `bt.Sizer` (Desktop ≥ 2.36) | use-a-bot-sizer |
| Params style | dict `params = {...}` in examples | use-a-bot-sizer |
| Code checks | Studio runs unspecified "bot code checks"; they can be disabled per account via `dangerous_policy_violation.txt` | tradelocker.com/how-to/disable-bot-code-checks/ |
| Min lot | 0.01 (platform marketing page) | tradelocker.com/desktop/ |
| Logging, tz, order types, brackets, multi-feed, Python version | **Not documented** | — |
| Strategy storage | "Your strategies are stored locally on your device" | tradelocker.com/studio/ |

Do **not** disable the code checks. We stay inside whatever Studio allows.

### Code-check log
| Date | Studio message | Fix |
|---|---|---|
| 2026-12-07 | "Security policy violated in strategy — Import of modules is not allowed: ['sys', 'zoneinfo']; Use of functions is not allowed: ['getattr' ×13]" | probe v2: removed both imports and every getattr() |

## 2. Probe results — EURUSD H1 (v2), USDJPY H1 + EURGBP M15 (v3), Studio release 3.21.48, 2026-12-07
Raw excerpts: `probe_logs/`. ✅ = confirmed in Studio, ❓ = still open.

| Question | Studio answer | Design consequence |
|---|---|---|
| Engine | ✅ Backtrader 1.9.78.123 (stock), broker `tl_bt_adapter.backbroker.TLBackBroker`, feed `TLData`, comminfo `TLCommInfo`; numpy 1.26.4, pandas 2.2.3 load | local harness uses the same Backtrader version |
| Imports / builtins | ✅ code check bans `sys`, `zoneinfo`, `getattr()` (see log below) | bot imports only backtrader/math/datetime; no getattr |
| Symbol name | ✅ `EURUSD.X` (symbolId 6920), feed name `EURUSD.X_60_Minutes` | CONFIG `SYMBOL` must match; bot checks `data._name` starts with it |
| print() visible | ✅ yes, in the backtest log | `PROBE|`/`BOT|` prefixed logs work |
| Data timezone | ✅ **UTC** (`tz=UTC`). Proof: weekly open bar = Sun 22:00 UTC before 10 Mar 2024 (9×) and 21:00 UTC after (16×), i.e. 17:00 New York both times; busiest hours 12–15 UTC | `DATA_UTC_OFFSET_HOURS = 0` |
| Bar timestamp | ✅ **bar CLOSE time minus 1 ms** (bar 22:00–23:00 is stamped 22:59:59.999) | bar start = stamp rounded up to the hour − 1 bar; `BAR_TIME_IS_OPEN = False`. Session/time filters must use the bar's **start** |
| Price side | ✅ `data_side=bid`: candles are BID prices | longs are entered and shorts exited at the ask in reality → spread cost not in Studio backtests |
| Costs in Studio backtest | ✅ commission **0**, no spread (buys fill at bid), no slippage, no swap | **Studio ROI is cost-free and optimistic.** Use Studio only for parity of trade logic; costs live in the local harness |
| Fills | ✅ market orders fill at the **next bar's open**; limit fills at the limit price | same as local Backtrader → parity possible |
| Weekend / gaps | ✅ **No gaps inside the week.** Every "small gap" is on Friday: the **last bar of the week is relabelled to Fri 23:59:59**. H1: bars run to the 20:00–21:00 bar (winter) / 19:00–20:00 (summer), then the final hour is stamped 23:59. M15: same, to 21:30–21:45 / 20:30–20:45. Its prices continue the previous bar (real data, wrong stamp) | never use the Friday 23:59 stamp as a real time; entries stop Fri 17:00 UTC and positions are flat by 20:00 UTC, so the bot never acts on that bar. Week opens Sun 21:00/22:00 UTC = 17:00 New York |
| `size` meaning | ✅ **LOTS.** size 0.01 → exec_value 1097.54 = 0.01 × 100,000 × 1.09754; P&L 13.3 pips × 0.01 lot = $1.33 | risk sizing in lots, `lot_size` 100,000 |
| Lot step / min / max | ✅ lot_step 0.01 (min 0.01), **max 50 lots per order**, tick 0.00001 | round lots DOWN to 0.01; cap at 50 |
| Instrument info in code | ✅ direct reads work: `data.lot_size` 100000, `data.lot_step` 0.01, `data.tick_size` (1e-05, JPY 0.001), `data.instrument_id`, `data.trade_session` (timeZone America/New_York, holiday list); `comminfo.get_exposure_per_lot(price)` = 100,000 units | bot reads these with CONFIG fallbacks |
| Leverage / margin | ✅ comminfo leverage **50** (funded 1:50): margin = notional / 50 (0.01 lot EURUSD → $21.95). The Studio "margin" field (25000) = starting cash **and** max total margin | margin check < 50% of equity, computed as Σ notional/50 |
| `getvalue()` | ✅ **equity incl. open P&L** (d value / d(size·price) = 100,000) | daily guard, floor, Goat Guard use `getvalue()` |
| `getcash()` | ✅ **balance minus margin in use** (drops by $21.95 on a 0.01-lot open), so NOT the balance | balance = start + Σ closed `trade.pnlcomm`, tracked by the bot |
| P&L / margin currency | ✅ **Everything is in USD (account currency).** USDJPY: P&L multiplier = 100,000 / USDJPY (≈ 689 at 145), 0.01 lot = $1,000 notional = $20 margin. EURGBP: multiplier ≈ 100,000 × GBPUSD (126,800–128,600 in Mar 2024), so a GBPUSD rate is used internally even though the conversion-feed label says EURGBP; 0.01 lot = $1,085 notional (in USD via EURUSD) | pip value per lot in USD: USD-quoted pairs $10; JPY pairs 1000 / USDJPY; crosses 10 × (quote→USD rate). Bot: CONFIG `QUOTE_USD_MODE` = `usd` / `invert` / `rate`, and after each fill it re-measures the rate from `exec_value` |
| Order types | ✅ Market, Limit, **Stop entry fills at its price** (USDJPY), bracket OCO works both ways (stop hit → TP cancelled; TP hit → stop cancelled). ❌ StopTrail rejected | trail in `next()`. Note: stops fill exactly at the stop price, even after gaps → Studio is optimistic on gap losses |
| Prices not on tick grid | ✅ auto-rounded with a WARNING | bot rounds prices to `tick_size` itself |
| cancel() | ✅ works | |
| buy_bracket / sell_bracket | ✅ work: 3 orders, stop leg filled, TP leg auto-cancelled (OCO) | brackets usable for entry + stop + TP |
| close() and a separate stop | ✅ **stop stays alive after close()** (orphan) | bot always cancels its own stop/TP orders when it closes |
| `broker.get_orders_open()` | ✅ works | startup cleanup, orphan checks |
| Opposite order | ✅ nets to 0 in backtest. Live broker has `get_available_opposite_position_sizes` → **live may open a hedge** | never send an opposite-side entry; exits only via close() / bracket legs; assert no position before entry |
| Indicators | ✅ EMA, SMA, ATR, ADX, DMI, BollingerBands, Highest, Lowest, RSI, MACDHisto, CrossOver, Stochastic. `MACD` has **no** `.histo` | use built-ins; note warm-up crash pitfall below |
| Data feeds | ✅ 1 feed; `resampledata` exists on cerebro but the strategy can't add feeds | H4 logic: run Studio at 4H resolution, or build H4 bars from H1 inside the bot |
| `add_timer` | ✅ available | |
| Warm-up | ✅ backtest starts at the chosen start date with no extra history (`first_candle_dt` = start); first `next()` after the longest indicator (bar 199 for EMA200). `num_prefill_candles` = None | backtests must start ≥ 1 month before the period of interest; live preload ❓ |
| Default sizer | log says `TLLotSizer`; `getsizer()` says FixedSize(1) | bot always passes `size=` explicitly |
| Log clock | Studio's own `[STRATEGY]` lines are in your **PC's local time (−08:00)**; PROBE lines are UTC | read bot logs by the UTC stamp |

## 3. Local Backtrader pitfalls already found

1. **`setcommission(leverage=...)` double-counts open P&L in `getvalue()`** for
   futures-style (non-stocklike) commission. Measured d(value)/d(size·price)
   = 199,011 instead of 100,000. The local harness models FX with
   `mult=100000, margin=<per-lot margin>, stocklike=False` and **no** `leverage=`.
2. Stock Backtrader **crashes (IndexError) when the data has fewer bars than the
   longest indicator warm-up** (e.g. EMA200 on a 150-bar backtest). Studio
   backtests must cover enough bars; the final bot must also survive short
   histories (guard or compute indicators manually).
3. `close()` does not cancel a pending protective stop. Any "manual stop"
   design must cancel its own stop when it closes, or an orphan stop can later
   open a position in the opposite direction.
4. `bt.indicators.MACD` has no `histo` line; only `MACDHisto` does.

## 4. Open questions for the user / GFT / TradeLocker
See `GFT_RULES.md` §Open questions.

## 5. Settled by the probe
| Item | Value |
|---|---|
| `DATA_UTC_OFFSET_HOURS` | 0 (UTC) |
| `BAR_TIME_IS_OPEN` | False: stamp = bar close − 1 ms; last bar of the week stamped Fri 23:59 |
| `USE_BRACKET` | True (works; OCO both ways) |
| size | lots, 100,000 units, step 0.01, max 50 per order |
| equity | `getvalue()`; balance tracked from closed trades (`getcash()` excludes margin) |
| P&L currency | USD for every pair (platform converts) |

### Still open: only a live/demo run can answer (Phase 4/5)
1. Live history preload: does a launched bot get past candles at once, or wait ~200 bars?
2. Live netting vs hedging: does an opposite-side order close the position, or open a second one? (The bot never sends one; this is a safety check.)
3. Real commission and spread on GFT fills (compare to the Studio cost-free numbers).
4. Whether `print()` output is visible while a bot runs live, and where.
