# Fast screen of intraday edges

Quick day-by-day engine (fast_intraday.py), US session 09:30-16:00 NY, exit 15:59. In-sample before 2022-01-25, out-of-sample after. Costs: NAS100 2.5 pts at 30,000, SPX500 0.5 pt at 5,000, BTC 0.04% (all round trip, scaled with price); main columns at 1.5x. Risk 0.35% per trade for the money columns. Monte Carlo resamples whole days to +8% or the bot's -7% stop. All rules written before any result was seen; RANDOM = same days and stops with a coin-flip side (mean of 3 seeds).

## Out-of-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NAS100 | ORB5 | 587 | 34.2 | 1.30 | 1.25 | 1.23 | +0.169 | -0.008 | 8.41 | 1.14 | 10 | 84.7 | 15.2 | 164 |
| NAS100 | ORB5_VOLREGIME | 288 | 34.7 | 1.36 | 1.32 | 1.30 | +0.208 | +0.026 | 6.27 | 0.48 | 10 | 89.5 | 9.7 | 313 |
| NAS100 | ORB5_TREND | 289 | 35.3 | 1.38 | 1.33 | 1.31 | +0.220 | +0.008 | 4.51 | 1.14 | 9 | 91.6 | 7.9 | 304 |
| NAS100 | ORB15 | 523 | 43.4 | 1.37 | 1.32 | 1.30 | +0.167 | +0.103 | 4.84 | 0.85 | 6 | 96.3 | 3.6 | 237 |
| NAS100 | INTRADAY_MOMENTUM | 1085 | 40.3 | 1.01 | 0.91 | 0.86 | -0.045 | -0.017 | 27.17 | 0.68 | 14 | 10.2 | 89.7 | 182 |

## In-sample

| Market | Strategy | Trades | Win % | PF 0x | PF 1x | PF 1.5x | Exp R 1x | Random Exp R 1x | Max DD % | Worst day % | Lose streak | MC pass % | MC -7% % | Median days |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NAS100 | ORB5 | 1473 | 29.3 | 1.26 | 1.20 | 1.17 | +0.142 | +0.089 | 17.44 | 0.40 | 28 | - | - | - |
| NAS100 | ORB5_VOLREGIME | 711 | 29.5 | 1.33 | 1.28 | 1.26 | +0.200 | +0.136 | 11.96 | 0.39 | 17 | - | - | - |
| NAS100 | ORB5_TREND | 703 | 30.0 | 1.25 | 1.19 | 1.16 | +0.133 | +0.058 | 14.56 | 0.40 | 13 | - | - | - |
| NAS100 | ORB15 | 1379 | 40.6 | 1.21 | 1.16 | 1.14 | +0.088 | +0.075 | 9.00 | 0.45 | 13 | - | - | - |
| NAS100 | INTRADAY_MOMENTUM | 2766 | 40.5 | 1.07 | 0.94 | 0.88 | -0.033 | -0.041 | 69.35 | 0.47 | 13 | - | - | - |

