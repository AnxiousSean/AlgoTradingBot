# Crypto (BTC) short-timeframe scalping scan

Data: Binance BTCUSDT 1-minute, 2017-08-17 to 2026-12-05. In-sample before 2024-02-19, out-of-sample after. Costs 0.04% of price round trip (1.5x = 0.06%). Entry next bar open; stop live at once; target only after the 2-minute minimum hold; stop assumed first if both hit in one bar. No entries 23:00-24:00 UTC or Friday 21:00 to Monday 03:00 UTC. One trade at a time per strategy. Settings fixed in advance; nothing tuned.

Your goal: profit factor >= 3 and win rate 65-70%. Acceptance bar from before: PF >= 1.25 at 1.5x costs out-of-sample.

## Out-of-sample (2024-02-19 on)

| Strategy | Trades | /day | Win % 0x | PF 0x | Win % 1x | PF 1x | Win % 1.5x | PF 1.5x | Exp R 1.5x | Avg win R | Avg loss R | Median hold min | Random-side PF 1x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RSI2_FADE_1m | 68635 | 94.1 | 60.3 | 1.02 | 48.9 | 0.30 | 36.2 | 0.15 | -0.621 | 0.32 | -1.15 | 3 | 0.31 |
| RSI2_FADE_TREND_1m | 22441 | 30.8 | 60.7 | 1.00 | 48.7 | 0.28 | 35.5 | 0.14 | -0.630 | 0.29 | -1.13 | 4 | 0.29 |
| PULLBACK_15mTREND | 51397 | 70.5 | 54.6 | 1.03 | 45.2 | 0.28 | 32.9 | 0.14 | -0.807 | 0.39 | -1.39 | 3 | 0.29 |
| BB_FADE_5m | 4386 | 6.0 | 46.5 | 0.73 | 42.1 | 0.53 | 39.8 | 0.45 | -0.231 | 0.48 | -0.70 | 30 | 0.73 |
| VWAP_FADE_REALVOL | 2034 | 2.8 | 53.3 | 0.96 | 49.3 | 0.72 | 46.9 | 0.62 | -0.101 | 0.35 | -0.50 | 30 | 0.76 |
| VOLUME_SPIKE_FADE | 4526 | 6.2 | 60.9 | 1.09 | 54.8 | 0.48 | 46.5 | 0.30 | -0.401 | 0.37 | -1.07 | 3 | 0.45 |
| LIQ_SWEEP_60m | 29580 | 40.6 | 27.3 | 1.24 | 26.4 | 0.58 | 25.7 | 0.42 | -0.888 | 2.53 | -2.07 | 5 | 0.53 |
| RSI2_FADE_1m_WIDE | 62591 | 85.8 | 66.9 | 0.96 | 53.1 | 0.30 | 38.8 | 0.15 | -0.431 | 0.20 | -0.83 | 4 | 0.30 |
| RSI2_FADE_5m | 23235 | 31.9 | 59.9 | 0.81 | 59.0 | 0.52 | 58.0 | 0.40 | -0.265 | 0.31 | -1.06 | 15 | 0.62 |

## In-sample (2017-2024)

| Strategy | Trades | /day | Win % 0x | PF 0x | Win % 1x | PF 1x | Win % 1.5x | PF 1.5x | Exp R 1.5x | Avg win R | Avg loss R | Median hold min | Random-side PF 1x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RSI2_FADE_1m | 150329 | 88.5 | 61.5 | 1.02 | 56.1 | 0.45 | 49.2 | 0.29 | -0.423 | 0.35 | -1.17 | 4 | 0.44 |
| RSI2_FADE_TREND_1m | 48991 | 28.9 | 61.5 | 1.00 | 55.7 | 0.42 | 49.0 | 0.27 | -0.427 | 0.32 | -1.15 | 4 | 0.43 |
| PULLBACK_15mTREND | 109032 | 64.2 | 56.6 | 1.03 | 52.3 | 0.43 | 46.0 | 0.27 | -0.539 | 0.43 | -1.37 | 3 | 0.42 |
| BB_FADE_5m | 11303 | 6.7 | 46.2 | 0.66 | 42.3 | 0.50 | 40.3 | 0.44 | -0.244 | 0.47 | -0.73 | 30 | 0.77 |
| VWAP_FADE_REALVOL | 5368 | 3.2 | 54.7 | 0.92 | 50.6 | 0.73 | 49.0 | 0.65 | -0.091 | 0.34 | -0.51 | 30 | 0.81 |
| VOLUME_SPIKE_FADE | 7788 | 4.6 | 57.3 | 0.96 | 55.0 | 0.59 | 52.2 | 0.46 | -0.279 | 0.46 | -1.09 | 3 | 0.66 |
| LIQ_SWEEP_60m | 65371 | 38.5 | 31.0 | 1.13 | 29.8 | 0.61 | 28.9 | 0.47 | -0.658 | 2.04 | -1.76 | 5 | 0.55 |
| RSI2_FADE_1m_WIDE | 137994 | 81.3 | 67.3 | 1.00 | 60.7 | 0.45 | 52.9 | 0.29 | -0.288 | 0.23 | -0.87 | 5 | 0.45 |
| RSI2_FADE_5m | 49308 | 29.0 | 60.4 | 0.86 | 59.2 | 0.62 | 58.1 | 0.52 | -0.197 | 0.36 | -0.97 | 16 | 0.73 |

## Strategy definitions

- **RSI2_FADE_1m**: 1m RSI(2)<5 buy / >95 sell; target 1xATR, stop 2xATR, 15 min
- **RSI2_FADE_TREND_1m**: as above, only with the 1m EMA200 trend
- **PULLBACK_15mTREND**: 15m-EMA50 trend, 1m RSI(3) pullback <20/>80; target 1xATR, stop 1.5xATR, 20 min
- **BB_FADE_5m**: 5m close outside Bollinger(20,2.5); target middle band, stop 1x that distance, 30 min
- **VWAP_FADE_REALVOL**: real-volume UTC VWAP, close beyond 2.5 SD; target VWAP, stop 1x that distance, 30 min
- **VOLUME_SPIKE_FADE**: 1m volume >5x avg with candle >2xATR: fade; target half the candle, stop = candle, 15 min
- **LIQ_SWEEP_60m**: sweep of prior 60-min high/low that closes back inside: fade; target 60m midpoint, stop past the sweep, 30 min
- **RSI2_FADE_1m_WIDE**: 1m RSI(2) fade; target 1xATR, stop 3xATR (classic high-win-rate shape), 15 min
- **RSI2_FADE_5m**: 5m RSI(2)<10 / >90; target 1x 5m-ATR, stop 2x, 60 min
