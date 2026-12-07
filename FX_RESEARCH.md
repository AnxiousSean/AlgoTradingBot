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

## Phase 2: strategy candidates (2026-12-07), in-sample 2017–2022 only

**Setup.** `fx/strategies.py` (four candidates on a shared `GuardedStrategy`), `fx/propguard.py` (risk module,
8 tests in `tests/test_propguard.py`), runner `fx/phase2.py`, results in `reports/fx/phase2/`. Each run is one pair on
its own $25k account, 0.5% risk, default costs, full PropGuard **except the two permanent halts** (−6% drawdown,
floor): those would switch a losing strategy off for most of a year and hide whether it has an edge. Phase 3 applies them.
Out-of-sample data was not touched.

Harness changes: bracket stop/target legs are active on the entry bar (Backtrader activates them one bar late, which
hid stops hit inside the entry bar); swap is now attributed to each trade and included in R.

### Control D (London breakout) — must lose
| Costs | Trades | PF | Avg R (s.e.) |
|---|---|---|---|
| default | 8,286 | 0.82 | −0.105 (0.013) |
| zero | 8,203 | 1.00 | +0.004 (0.013) |

Loses on every pair and in every year after costs, ~0R before costs. **No sign of a harness bug.**

### Baselines (parameters from the brief)
| Cand. | Trades | PF | Avg R |
|---|---|---|---|
| A trend pullback H1, 6 pairs | 3,638 | 0.78 | −0.075 |
| B Donchian H4, 6 pairs | 1,393 | 0.76 | −0.122 |
| B, holding over weekends (info only) | 1,031 | 0.68 | −0.200 |
| C quiet-session MR M15, EURGBP+AUDCAD | ~2,400 | 0.33 | −0.59 |

C fix: "stop 1×ATR beyond the band" put the stop on the wrong side of the entry when the close was already more than
1 ATR outside the band. The stop is now measured from the band or the close, whichever is further out.

### In-sample grids (≤ 4 parameters, choice = neighbour-smoothed plateau)
| Cand. | Grid | Best plateau | Trades | PF | Avg R | Positive pairs / years |
|---|---|---|---|---|---|---|
| A | adx_min 15/20/25, pb_atr .3/.5/.8, chand_atr 2/2.5/3.5, time_bars 24/48/96 (81) | 25, 0.5, 2.0, 96 | 2,355 | 0.82 | −0.057 | 0/6, 1/6 |
| B | entry_n 20/40/55/80, exit_n 10/20/30, stop_atr 1.5/2/3 (36) | 20, 10, 3.0 | 2,410 | 0.81 | −0.064 | 1/6, 1/6 |
| C | bb_dev 2/2.2/2.5, adx_max 15/20/25, stop_atr 1/2/3 (27) | 2.5, 15, 3.0 | 505 | 0.52 | −0.134 | 0/2, 0/6 |

**Not one of 144 settings is profitable in-sample after costs.**

### Where the edge goes (best setting of each, in-sample)
| Cand. | Zero cost | Commission per round trip ($2.50/side) | + no slippage | Default |
|---|---|---|---|---|
| A | +0.010R (PF 1.01) | −0.046R | −0.034R | −0.057R |
| B | −0.015R (PF 0.97) | | | −0.064R |
| C | **+0.100R (PF 1.55, ~4 s.e.)** | −0.097R | −0.051R | −0.134R |

A and B have no edge even before costs. C has a real but small raw edge (quiet-hours reversion), but its
typical stop is a few pips and a quiet-hours round trip costs about as much as it earns, so it loses even with optimistic costs.

### Verdict
**No candidate goes to Phase 3.** The bar (out-of-sample PF ≥ 1.25) is far above anything seen even in-sample, so
running the out-of-sample test would only spend it. Per the brief, the bar is not lowered.

## Phase 2b: second round, H4 multi-day candidates (2026-12-07), in-sample only

Idea: longer holds with wider stops so costs are a smaller share of each trade. All on H4 bars (daily lookbacks =
6 H4 bars per day, so no daily-candle alignment question in Studio), same PropGuard and rules, flat every Friday.

| Cand. | Rule | Grid |
|---|---|---|
| E weekly momentum | Monday 08:00 UTC: direction of the last N-day return; stop k×ATR; exit Friday | lookback 20/60/120/240 d, stop 4/6/9 ATR (12) |
| F trend + RSI(2) pullback | above (below) SMA(n): buy RSI(2) < th (sell > 100−th); exit on close beyond SMA5, time stop or Friday | th 5/10/20, n 100/200/400, stop 2/3/4.5 ATR, time 6/12/24 bars (81) |
| G prior-week breakout | close beyond last week's high/low + buffer, one a week; optional 60-day momentum filter; exit Friday | buffer 0/0.25/0.5 ATR, stop 2/3/4.5 ATR, filter 0/1 (18) |

| Cand. | Best plateau | Trades | PF | Avg R | Zero-cost avg R (s.e.) | Positive pairs / years |
|---|---|---|---|---|---|---|
| E | 120 d, 9 ATR | 1,833 | 0.90 | −0.015 | +0.011 (0.010) | 1/6, 1/6 |
| F | th 10, SMA 200, 4.5 ATR, 12 bars | 2,477 | 0.86 | −0.017 | +0.008 (0.006) | 0/6, 2/6 |
| G | 0.5 buffer, 4.5 ATR, no filter | 1,248 | 0.79 | −0.062 | −0.020 (0.019) | 1/6, 1/6 |

Costs per trade are now small (≈ 0.025R for E and F), but there is nothing for them to eat: before costs E and F
make about +0.01R per trade, within about one standard error of zero. **None of 111 settings is profitable in-sample.**

### Phase 2 overall verdict
Seven designs (A, B, C, E, F, G, plus the control D), 255 settings, six pairs, 2017–2022: **no candidate reaches even
PF 1.0 in-sample after costs**, against a Phase 3 bar of PF ≥ 1.25 out-of-sample. The only real raw edge found is C
(quiet-hours mean reversion, +0.10R before costs), which costs remove. Out-of-sample data remains untouched.

## Gold: test of the user's Studio RSI bot (2026-12-07), in-sample 2017–2022 only

**The Studio run (XAUUSD M1, 17 Nov – 7 Dec 2026, RSI 14 35/65, long only, 0.03 lots, no stop)** reported +0.43%. Its
order 380 (26 Nov, Thanksgiving) sold at **5373.93** while gold traded at ~3568 just before and after: a bad tick that
likely made a ~$5,400 phantom profit (if 1 lot = 100 oz). Studio backtests also charge no spread or commission.

**Replica** (`fx/gold_rsi.py`): same rule and Backtrader RSI, HistData XAUUSD M1 2016–2022 (week and daily break
restart at 18:00 New York as expected), 100 oz per lot, costs 25¢/oz spread, $5/lot/side, 5¢ slippage per fill,
$30/lot/night swap (all assumptions). Each year on its own $25k account.

| Costs | Trades | Net 2017–2022 | Profitable years | Worst drawdown |
|---|---|---|---|---|
| none | 14,262 | +$5,592 (+$0.39/trade) | 6/6 | $707 |
| spread only | 14,262 | −$10,103 | 0/6 | $2,322 |
| full | 14,262 | −$19,744 (−$1.38/trade) | 0/6 | $3,897 |

**Sensitivity** (RSI period 7/14/21 × levels 25/75, 30/70, 35/65, 40/60; 12 settings): all 12 make money before
costs in (almost) every year, and **all 12 lose after costs**. The best, RSI 21 at 25/75, makes $1.05 a trade
before costs and loses $1,628 over six years after them (1,084 trades). Every setting loses $1.06–$1.53 per trade.

**Verdict:** a real but small dip-buying edge in gold (13–35¢/oz per trade) that costs of ~45¢/oz per round trip
(25¢ spread + commission + slippage) more than eat. Break-even needs roughly a 13¢ spread and no commission. Not tradable
on the funded account as is. Out-of-sample data (2023+) was not downloaded or used.

### GFT costs rerun (2026-12-07)

GFT (from the user): "$5 per round lot" on forex and metals, raw variable spreads. Read as **$5 per lot round trip =
$2.50 per side**, half the $5/side used so far. Gold rerun with friendlier costs: raw spread 10/15/20¢/oz (still ×1.5 in
Asia, ×6 around the 17:00 New York rollover), $2.50/side, 2¢ slippage per fill, $30/lot/night swap kept.

| Setting | 10¢ spread | 15¢ spread | 20¢ spread |
|---|---|---|---|
| RSI 14 35/65 (user's), 14,262 trades | −$5,620 (−$0.39/trade) | −$8,759 | −$11,898 |
| RSI 14 25/75, 3,624 trades | −$777 (−$0.21) | −$1,566 | −$2,355 |
| RSI 21 25/75, 1,084 trades | −$598 (−$0.55) | −$822 | −$1,046 |
| RSI 21 30/70, 3,001 trades | −$259 (−$0.09) | −$902 | −$1,545 |

All 12 lose over 2017–2022; at most 2 of 6 years profitable. Before commission and swap, the 25/75 and 30/70 settings
are positive at 10–15¢, so overnight swap on the longer holds is what tips them negative; a swap-free account at a
≤10¢ spread would be roughly break-even, not a clear edge. **FX conclusions unchanged:** the Phase 2 half-commission,
no-slippage check was already negative for every candidate.
