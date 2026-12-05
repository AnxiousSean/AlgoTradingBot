# Fast screen of intraday edges

Quick day-by-day engine (fast_intraday.py), US session 09:30-16:00 NY, exit 15:59. In-sample before 2022-01-25, out-of-sample after. Costs: NAS100 2.5 pts at 30,000, SPX500 0.5 pt at 5,000, BTC 0.04% (all round trip, scaled with price); main columns at 1.5x. Risk 0.35% per trade for the money columns. Monte Carlo resamples whole days to +8% or the bot's -7% stop. All rules written before any result was seen; RANDOM = same days and stops with a coin-flip side (mean of 3 seeds).

## Out-of-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SPX500 | ORB5 | 565 | 28.1 | 1.22 | 1.14 | 1.10 | +0.103 | +0.079 | 17.89 | 0.41 | 14 | 62.3 | 37.7 | 157 |
| SPX500 | ORB5_VOLREGIME | 282 | 29.1 | 1.32 | 1.24 | 1.21 | +0.175 | +0.092 | 11.79 | 0.40 | 10 | 76.5 | 22.8 | 294 |
| SPX500 | ORB5_TREND | 276 | 29.0 | 1.32 | 1.23 | 1.19 | +0.172 | +0.062 | 7.44 | 0.41 | 12 | 76.9 | 22.0 | 301 |
| SPX500 | ORB15 | 537 | 35.8 | 1.07 | 1.01 | 0.98 | +0.007 | +0.111 | 12.32 | 0.40 | 13 | 39.8 | 58.6 | 319 |
| SPX500 | INTRADAY_MOMENTUM | 1088 | 37.8 | 1.06 | 0.90 | 0.84 | -0.053 | -0.082 | 39.49 | 0.43 | 22 | 10.3 | 89.7 | 145 |

## In-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SPX500 | ORB5 | 1275 | 27.1 | 1.27 | 1.17 | 1.13 | +0.130 | +0.145 | 31.31 | 0.54 | 20 | - | - | - |
| SPX500 | ORB5_VOLREGIME | 475 | 25.1 | 1.25 | 1.17 | 1.13 | +0.131 | +0.090 | 13.66 | 0.43 | 18 | - | - | - |
| SPX500 | ORB5_TREND | 589 | 25.1 | 1.06 | 0.98 | 0.94 | -0.018 | +0.074 | 36.09 | 0.50 | 19 | - | - | - |
| SPX500 | ORB15 | 1209 | 36.2 | 1.20 | 1.13 | 1.10 | +0.080 | +0.022 | 23.91 | 0.41 | 15 | - | - | - |
| SPX500 | INTRADAY_MOMENTUM | 2331 | 37.2 | 1.03 | 0.88 | 0.81 | -0.073 | -0.064 | 113.02 | 0.48 | 13 | - | - | - |

