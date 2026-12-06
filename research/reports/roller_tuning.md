# ROLLER (crypto RSI Rollercoaster) - tuning report

Binance BTCUSDT, 5-minute bars, 24/7, 2017-08-17 to 2026-12-05. Tuned on in-sample only (before 2024-02-19); out-of-sample looked at once, after the choice. Costs 0.04% round trip; tuning and main results at 1.5x (0.06%).

Rules: trend = close vs SMA(trend); long when RSI(14) < lo in an uptrend, short when RSI > 100-lo in a downtrend; only when ATR(14) < calm x its 100-bar average. Exit when RSI crosses exit_rsi (100-exit_rsi for shorts), at a stop of stop x ATR(14), or after hold bars.

Grid: {'lo': [20, 25, 30, 35], 'exit_rsi': [50, 55, 60], 'stop': [1.5, 2.0, 3.0, 4.0], 'hold': [12, 24, 48], 'trend': [100, 200, 400], 'calm': [1.25, 1.5, 2.0]} = 1296 settings. Choice = best in-sample NEIGHBOURHOOD (median PF of the setting and its one-step neighbours), at least 1,500 in-sample trades.

**Chosen: {'lo': 35, 'exit_rsi': 55, 'stop': 4.0, 'hold': 48, 'trend': 200, 'calm': 1.25}** (neighbourhood median PF 1.06, own in-sample PF 1.07, 2812 trades).

Best 5 single settings in-sample (for comparison; not chosen because a lone peak is usually luck):

- {'lo': 25, 'exit_rsi': 55, 'stop': 4.0, 'hold': 48, 'trend': 200, 'calm': 1.5}: PF 1.92, 154 trades, neighbourhood 1.71
- {'lo': 25, 'exit_rsi': 55, 'stop': 4.0, 'hold': 48, 'trend': 200, 'calm': 1.25}: PF 1.90, 135 trades, neighbourhood 1.58
- {'lo': 25, 'exit_rsi': 55, 'stop': 4.0, 'hold': 24, 'trend': 200, 'calm': 1.5}: PF 1.77, 154 trades, neighbourhood 1.55
- {'lo': 25, 'exit_rsi': 55, 'stop': 4.0, 'hold': 48, 'trend': 200, 'calm': 2.0}: PF 1.74, 166 trades, neighbourhood 1.48
- {'lo': 25, 'exit_rsi': 50, 'stop': 4.0, 'hold': 24, 'trend': 200, 'calm': 1.5}: PF 1.74, 154 trades, neighbourhood 1.35

## Chosen setting

| Period | Costs | Trades | Trades/day | Win % | Avg win R | Avg loss R | Exp. R | PF | Median hold min |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| In-sample | 0x | 2812 | 1.2 | 68.7 | 0.57 | -0.89 | +0.115 | 1.42 | 85 |
| In-sample | 1x | 2812 | 1.2 | 67.3 | 0.52 | -0.91 | +0.053 | 1.18 | 85 |
| In-sample | 1.5x | 2812 | 1.2 | 66.4 | 0.50 | -0.92 | +0.022 | 1.07 | 85 |
| Out-of-sample | 0x | 1427 | 1.4 | 62.6 | 0.65 | -0.90 | +0.070 | 1.21 | 80 |
| Out-of-sample | 1x | 1427 | 1.4 | 61.2 | 0.57 | -0.98 | -0.028 | 0.93 | 80 |
| Out-of-sample | 1.5x | 1427 | 1.4 | 60.0 | 0.54 | -1.00 | -0.078 | 0.81 | 80 |

## Real signal vs random direction (same entries, stops and exits; 1x costs)

- In-sample: real +0.053 R (PF 1.18), random +0.004 R (PF 1.02)
- Out-of-sample: real -0.028 R (PF 0.93), random -0.071 R (PF 0.76)

## Year by year (chosen setting, 1.5x costs)

| Year | Trades | Win % | PF | Exp. R | Sample |
|---|---:|---:|---:|---:|---|
| 2017 | 172 | 68.0 | 1.50 | +0.146 | in |
| 2018 | 475 | 72.4 | 1.41 | +0.099 | in |
| 2019 | 414 | 68.4 | 1.12 | +0.034 | in |
| 2020 | 360 | 66.9 | 1.06 | +0.018 | in |
| 2021 | 449 | 65.9 | 1.19 | +0.056 | in |
| 2022 | 455 | 64.8 | 0.97 | -0.008 | in |
| 2023 | 432 | 59.7 | 0.73 | -0.115 | in |
| 2024 | 483 | 59.2 | 0.81 | -0.077 | in |
| 2025 | 500 | 58.8 | 0.74 | -0.107 | out |
| 2026 | 499 | 61.9 | 0.88 | -0.047 | out |

## Out-of-sample PF of every setting (for transparency, NOT used to choose)

- median 0.71, 10th pct 0.30, 90th pct 0.89, share of settings with PF > 1: 4%; the chosen setting beats 75% of them.
- correlation between in-sample and out-of-sample PF across settings: 0.78 (near 0 = in-sample ranking says little about the future)
