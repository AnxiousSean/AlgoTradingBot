# FX research log (funded $25k GFT account, TradeLocker Studio)

## Phase 1: local research harness (2026-12-07)

### Data
| | |
|---|---|
| Source | HistData.com free M1 **bid** bars (Dukascopy refuses connections from the cloud session) |
| Pairs | EURUSD, GBPUSD, USDJPY, AUDUSD, EURGBP, AUDCAD (+ USDCAD only to convert AUDCAD P&L to USD) |
| Period | 2016-01-03 → 2026-11-13 (2016 = indicator warm-up) |
| Files | 147 zips, `data/fx/raw/histdata/` (245 MB, not in git); built by `fx/download_histdata.py` |
| Output | `data/fx/bars/{PAIR}_{M1,M15,H1,H4}.parquet`, UTC, labelled by bar **open** time (416 MB, not in git); built by `fx/build_data.py` |
| Quality report | `reports/fx/data_quality.json` |

**Timezone check.** HistData's documentation says "EST, no daylight saving", but the data shows
New York **local** time (DST-aware): the weekly open is at 17:00 and the US jobs-report (NFP) spike at 08:30 on
the raw clock, in summer and in winter (checked 2019 and 2024). Converted as America/New_York → UTC,
97% of weekly opens land on 17:00 New York; the rest are holiday or DST-change weeks.

**Validation (all pairs):** 370–540 duplicate minutes dropped per pair, 0 broken OHLC bars,
~1,500 weekend minutes dropped per pair (stray ticks after Friday's close), 26–120 one-minute spikes flagged (not removed).
Missing trading hours (H1) per year: **≤ 1% in every year except 2023**.

**2023 outage.** HistData is missing **13.4% of 2023's trading hours on every pair**, concentrated in
**Feb–Jul 2023** (about 30% of the 10:00–23:00 UTC hours; 611 one-hour holes, 90 two-hour holes). That
data can't be used to judge an hourly strategy, so `fx/config.py` defines `BAD_WINDOWS =
[2023-02-01, 2023-08-01)`: strategies hold no positions there and reports leave it out. The out-of-sample
period is therefore Jan 2023 + Aug 2023 → Nov 2026 (≈ 3.3 years). Optional fix: download that half-year
from Dukascopy on your own machine.

**Parity with GFT's own feed** (`tools/fx_parity_studio_probe.py`, same start dates as the Studio probes):
| Pair / TF | Bars HistData vs Studio | Indicators at the same bar |
|---|---|---|
| USDJPY H1, Jan–Jun 2024 | 3,092 vs 3,096 | EMA20/50/200, Bollinger, Highest55 within 0.003%; ATR +0.8%; RSI +0.3%; ADX −3.7% |
| EURUSD H1, Jan–Jun 2024 | 3,087 vs 3,099 | comparison bar missing in HistData (16 Jan 2024 17:00) |
| EURGBP M15, Mar–Apr 2024 | 3,988 vs 4,031 | comparison bar missing in HistData |

First bars (illiquid rollover hour) differ by 1–2 pips; liquid-hour prices agree. ADX is the indicator most sensitive to
small high/low differences between feeds, so a hard ADX threshold may flip on a few bars between local and Studio.

### Cost model (`fx/costs.py`), applied to every result
| Item | Value | Status |
|---|---|---|
| Spread | EURUSD 0.4, GBPUSD 0.8, USDJPY 0.5, AUDUSD 0.5, EURGBP 0.8, AUDCAD 1.2 pips (07:00–20:45 UTC); ×1.5 23:00–07:00; **×6 20:45–23:00** (rollover) | assumption: check against the live GFT feed |
| How it's applied | candles are bid; **buys fill and trigger at the ask** (bid + spread), sells at the bid | exact for bid data |
| Commission | **$5 per lot per side** | GFT says "$5 per lot"; per side assumed (the more expensive reading) |
| Slippage | 0.3 pip on every fill (stop, market **and** limit) | conservative |
| Swap | $5–7 per lot per night, **always a cost**, ×3 on Wednesday, charged at 17:00 New York | placeholder: read real values in TradeLocker instrument info |
| Gaps | a stop that the price gaps through fills at the bar's open, not at the stop | Studio fills at the stop: optimistic |
| Stress setting | spread ×1.5, slippage 0.5 pip (`costs.STRESS`) | used for sensitivity in Phase 3 |

### Harness (`fx/bt_harness.py`, `fx/base.py`, `fx/timeutil.py`)
Stock Backtrader 1.9.78.123, the same version as Studio. It behaves like Studio: size in lots, P&L and margin in USD,
1:50 margin, bars stamped at end − 1 ms, Market/Limit/Stop orders only, one feed. `fx/timeutil.py` computes New York
time and the 17:00 reset **without zoneinfo** (banned in Studio), so it can be pasted into the bot; it is tested against the
official timezone database every 30 minutes for 2016–2027.

Tests (`tests/test_fx_harness.py`, 13 passing): New York clock and 17:00 reset; P&L equal to Studio's own numbers
(EURUSD −$1.33, USDJPY −$0.7992); margin $21.95 per 0.01 lot; market orders fill at the **next** bar's open; exactly one spread
per round trip, long and short; swap ×3 on Wednesday; USDJPY P&L converted to USD.

### Sanity check: random entries (`tools/fx_random_entry_check.py`)
Random direction, 5% chance per bar 07:00–16:00 UTC, stop 1.5 × ATR(14), target 1.5R, H1, 2017–2022, 3 seeds per pair.
A harness without look-ahead must show ~0R with zero costs.

| Pair | Trades | Avg R, zero cost (z) | Avg R, with costs (z) | Swap paid |
|---|---|---|---|---|
| EURUSD | 1,823 | +0.004 (0.1) | −0.098 (−3.3) | $3,090 |
| GBPUSD | 1,824 | +0.030 (1.0) | −0.066 (−2.2) | $2,545 |
| USDJPY | 1,787 | −0.021 (−0.7) | −0.077 (−2.5) | $4,173 |
| AUDUSD | 1,794 | −0.054 (−1.9) | −0.143 (−4.9) | $3,119 |
| EURGBP | 1,814 | +0.016 (0.5) | −0.142 (−4.8) | $2,992 |
| AUDCAD | 1,787 | +0.010 (0.3) | −0.168 (−5.7) | $3,789 |

Zero-cost results are all within 2 standard errors of 0, so no look-ahead. Costs take 0.06–0.18R per trade
at an H1 stop of 1.5 ATR. **Any strategy must clear that before it has an edge.** Swap is extra (not in R here).

### Splits (`fx/config.py`, `fx/splits.py`)
- In-sample 2017-01-01 → 2022-12-31: all tuning happens here.
- Out-of-sample 2023-01-01 → 2026-11-13, minus the Feb–Jul 2023 outage: touched once per candidate, never tuned on.
- Walk-forward: 2-year train / 6-month test, rolling by 6 months, 15 windows (tests 2019H1 → 2026H1). The 2023H1
  test window is mostly outage and is reported as "insufficient data". Walk-forward re-tunes on each training window and judges
  only the following unseen half-year, so it tests the *procedure*. The parameters finally chosen still come from in-sample only.

### Open items for later phases
1. Real GFT spreads per pair at a few times of day, and the swap long/short values (TradeLocker → instrument info).
2. Commission per side vs round trip.
3. How Studio aligns H4 candles (UTC 00/04/08… assumed); matters only for candidate B.
4. Swap is not yet attributed to individual trades (R excludes it); Phase 2 adds per-trade swap.
