# Fast screen of intraday edges

Quick day-by-day engine (fast_intraday.py), US session 09:30-16:00 NY, exit 15:59. In-sample before 2022-01-25, out-of-sample after. Costs: NAS100 2.5 pts at 30,000, SPX500 0.5 pt at 5,000, BTC 0.04% (all round trip, scaled with price); main columns at 1.5x. Risk 0.35% per trade for the money columns. Monte Carlo resamples whole days to +8% or the bot's -7% stop. All rules written before any result was seen; RANDOM = same days and stops with a coin-flip side (mean of 3 seeds).

## Out-of-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | ORB5 | 672 | 23.7 | 1.53 | 1.33 | 1.25 | +0.279 | +0.103 | 13.17 | 0.55 | 23 | 70.8 | 29.2 | 82 |
| BTC | ORB5_VOLREGIME | 284 | 22.9 | 1.43 | 1.29 | 1.23 | +0.236 | +0.088 | 13.39 | 0.47 | 22 | 71.2 | 28.6 | 220 |
| BTC | ORB5_TREND | 364 | 24.7 | 1.77 | 1.54 | 1.44 | +0.454 | +0.262 | 10.30 | 0.55 | 16 | 82.3 | 17.7 | 126 |
| BTC | ORB15 | 654 | 32.3 | 1.26 | 1.14 | 1.08 | +0.094 | +0.114 | 17.41 | 0.45 | 13 | 60.6 | 39.3 | 177 |
| BTC | INTRADAY_MOMENTUM | 1269 | 40.4 | 1.10 | 0.80 | 0.68 | -0.083 | -0.126 | 63.38 | 0.47 | 14 | 0.4 | 99.6 | 84 |

## In-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | ORB5 | 610 | 18.2 | 1.35 | 1.16 | 1.08 | +0.147 | +0.099 | 48.10 | 0.60 | 28 | - | - | - |
| BTC | ORB5_VOLREGIME | 251 | 18.7 | 1.20 | 1.06 | 1.00 | +0.052 | +0.075 | 16.28 | 0.48 | 16 | - | - | - |
| BTC | ORB5_TREND | 310 | 18.1 | 1.20 | 1.02 | 0.95 | +0.020 | -0.028 | 28.95 | 0.60 | 17 | - | - | - |
| BTC | ORB15 | 560 | 27.7 | 1.13 | 1.01 | 0.96 | +0.008 | +0.018 | 37.83 | 0.52 | 17 | - | - | - |
| BTC | INTRADAY_MOMENTUM | 1152 | 39.8 | 1.04 | 0.80 | 0.71 | -0.079 | -0.096 | 52.46 | 0.49 | 15 | - | - | - |

