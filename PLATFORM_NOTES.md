# PLATFORM_NOTES — TradeLocker Studio

Status: **Phase 0 (FX restart, 2026-12-07), waiting for probe results from Studio.**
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

## 2. Probe results (fill in from Studio log)

| Question | Local stock Backtrader 1.9.78.123 (reference) | Studio | Design consequence |
|---|---|---|---|
| Backtrader version | 1.9.78.123 | ❓ | |
| Python version / imports allowed | py3.13; all stdlib + numpy/pandas | **Code check rejects `import sys`, `import zoneinfo`** (2026-12-07). Passed the check: backtrader, math, datetime, collections, json, statistics, time, numpy, pandas (whether they load at run time: ❓) | final bot uses only backtrader/math/datetime. **No zoneinfo → New York DST computed by hand** (2nd Sun Mar 07:00 UTC → 1st Sun Nov 06:00 UTC) |
| Banned built-in functions | none | **`getattr()` rejected by the code check.** Other dynamic builtins (setattr, eval, exec, open, `__import__`) assumed banned too | no dynamic attribute access; read attributes directly inside try/except; params via `p._getkwargs()` |
| print() visible? | yes | ❓ | |
| Data timezone | n/a (synthetic UTC) | ❓ (week-open bar time + hourly range profile) | |
| Bar resolution = chart resolution? | n/a | ❓ | |
| Bar timestamp = bar open or close? | n/a | ❓ | |
| `getvalue()` includes open P&L (equity)? | yes (ratio ≈ mult) | ❓ | daily guard source |
| `getvalue()` starting value = "margin" setting? | n/a | ❓ | |
| `size` meaning | depends on comminfo | ❓ (0.01 vs 1000 test, implied multiplier, `size_*_notional`) | lot rounding in PropGuard |
| Instrument metadata on feed/comminfo (pip size, lot step, contract size) | none | ❓ (`DATA_EXTRA`, `COMMINFO_EXTRA`) | else hard-code per pair in CONFIG |
| Margin per lot (leverage 1:100 eval) | configurable | ❓ (`exec_margin`, cash after open) | margin < 50% check |
| Commission charged in backtest | configurable | ❓ | |
| Market order fill | next bar open | ❓ | |
| Stop entry / Limit entry | work | ❓ | |
| cancel() | works | ❓ | |
| buy_bracket / sell_bracket (OCO) | work, other leg auto-cancels | ❓ | |
| StopTrail | works | ❓ | |
| close() leaves separate stop order alive (orphan) | **yes — must cancel manually** | ❓ | |
| Opposite order nets position (no hedge) in backtest | yes | ❓ | live may differ! |
| `broker.get_orders_open()` | works | ❓ | |
| Indicators EMA/SMA/ATR/ADX/DMI/BB/Highest/Lowest/RSI/MACD/MACDHisto/CrossOver/Stochastic | all OK, MACDHisto has `.histo`, plain MACD does not | ❓ | |
| Number of data feeds / resampledata | 1 / available on cerebro | ❓ | |
| `add_timer` | available | ❓ | |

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

## 5. Assumptions the PDB bot makes until the probe confirms them
| Assumption | CONFIG key | If the probe says otherwise |
|---|---|---|
| Bar timestamps are UTC | `DATA_UTC_OFFSET_HOURS=0` | set the offset |
| Bar stamped with its open time | `BAR_TIME_IS_OPEN=True` | set False |
| `buy_bracket(..., limitexec=None)` works | `USE_BRACKET=True` | set False (stop placed after fill) |
| `size` = lots, 1 lot = CONTRACT_SIZE coins | `CONTRACT_SIZE` | fix per instrument |
| `getvalue()` = account equity incl. open P&L | PropGuard daily/floor guards | rebuild equity from cash + positions |
| Backtrader notifies with order copies (local fact) | compare orders by `.ref` | already handled |
| History is available at launch | `WARMUP_DAYS=30` | add seed values to CONFIG |
