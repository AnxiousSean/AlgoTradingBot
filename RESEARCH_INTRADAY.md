# Intraday crypto research — hold until end of day (2026-12-06)

**Request:** short-timeframe intraday strategies, enter during the day and hold to
end of day, profit factor ≥ 3, win rate 60–70%, crypto.

**Answer: nothing tested meets PF ≥ 3 with WR ≥ 60%, in-sample or out-of-sample.**
The best robust result is PF ≈ 1.2–1.25 with a ~47% win rate.

## Setup
- Data: Binance spot 5-minute bars, BTC/ETH/XRP 2019-01 → 2026-10, SOL 2020-08 → 2026-10
  (`tools/fetch_binance.py`). Forex not included: the Dukascopy download was blocked in
  this cloud session; run the downloader on your own machine later.
- Day = GFT day, 17:00 → 17:00 New York (DST aware). Every trade is flat by 16:55 NY.
- Stop on every trade; one trade per coin per day; signals on closed bars; next-bar fills;
  stop beats target when both hit in one bar; stop gaps honoured.
- Cost: 0.03% of price per side (spread + slippage; GFT crypto commission is $0),
  plus sensitivity at +0.02% and +0.05% per side.
- Tuned on 2019–2023 only. 2024-01 → 2026-10 is out-of-sample.
- 178 configurations across 6 families (`research/strategies_intraday.py`,
  full table `reports/intraday_grid_cost0.0003.csv`).

## Results (4 coins pooled, R = multiples of the risk per trade)

| Family | Best in-sample config | IS trades / WR / PF | OOS trades / WR / PF |
|---|---|---|---|
| F3 prev-day high/low breakout + EMA20 trend | stop 1×ATR, entries until 12:00 NY | 3000 / 47% / 1.23 | 1922 / 48% / **1.25** |
| F2 momentum at London open (03:00 NY) | move > 0.5×ATR, stop 0.5×ATR | 915 / 43% / 1.20 | 621 / 46% / 1.23 |
| F1 opening-range breakout | Asia 00:00 UTC, 60-min range | 4026 / 30% / 1.21 | 2698 / 23% / 1.01 |
| F5 trend + RSI pullback | | 6613 / 47% / 1.03 | 4140 / 46% / 1.02 |
| F6 hour-of-day (data-mining control) | | 6613 / 50% / 1.10 | 4140 / 48% / 0.92 |
| F4 fade large moves (the "high win rate" idea) | | WR 61–67% but PF 0.80–0.91 | WR 60–66%, PF ≈ 0.8 (**loses**) |

- Highest PF of any config with ≥100 trades: 1.23 in-sample, 1.27 out-of-sample.
- Of the 4 configs with in-sample WR ≥ 60%, the best PF was 0.91.

**F3 breakout robustness:** PF > 1 in every year 2019–2026 (1.15–1.45), on every coin
out-of-sample (1.15–1.41), and PF 1.14 with +0.05%/side extra cost.
91% of trades exit at end of day; median stop distance 5.3% of price.

**F2 momentum:** works on weekdays (PF 1.34), loses on weekends (PF 0.67). It had flat
years in 2021, 2022 and 2024, so it's less reliable than F3.

## Why PF ≥ 3 with a 60–70% win rate isn't realistic
PF = (WR × avg win) / ((1 − WR) × avg loss). At 65% WR, PF 3 needs the average
win to be **1.6× the average loss** while still winning two trades in three. Those two
pull against each other: a high win rate comes from small targets and wide stops,
which shrinks the payoff ratio. Backtests that show both usually have look-ahead,
no costs, same-bar fill assumptions, or a handful of trades picked from thousands
of variants. The harness above was built to rule those out.

## What it means for the GFT challenge
At 0.5% risk per trade, F3's ~+0.05R average per trade needs about 300+ trades to reach
+8%. That's roughly 4–5 months at ~2–3 trades a day across 4 coins, which fits since
Phase 1 has no time limit. It does not make a fast pass.
