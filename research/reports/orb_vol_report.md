# ORB + quiet-market filter (real bot, NAS100)

Generated 2026-12-05 16:50 from 5094353 1-minute bars (2010-11-14 23:02:00 to 2026-11-13 21:14:00 UTC); 14 backtests in 2822 s. Each calendar year is a fresh $5,000 account with 400 days of warm-up. In-sample before 2022-01-26, out-of-sample after.

Filter: trade the 5-minute ORB only when yesterday's daily ATR(14), as % of price, is at least its median over the last 252 trading days. Everything else is the same ORB as before (range stop, exit at 16:00, one trade a day).

## In-sample (2010-2021)

| Setting | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak | MC pass % | MC bot -7% % | MC breach % | Median days |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no filter risk 0.35% 1.5x | 1452 | 29.1 | 2.91 | -1.03 | +0.116 | 1.14 | 43.36 | 14.27 | 0.38 | 27 | 71.3 | 21.7 | 0.0 | 237 |
| no filter risk 0.35% 1.0x | 1452 | 29.2 | 2.92 | -1.02 | +0.134 | 1.17 | 50.80 | 13.58 | 0.38 | 27 | 75.7 | 18.0 | 0.0 | 227 |
| no filter risk 0.5% 1.5x | 1452 | 29.1 | 2.91 | -1.03 | +0.116 | 1.13 | 56.24 | 18.03 | 0.54 | 27 | 67.6 | 31.5 | 0.0 | 143 |
| no filter risk 0.5% 1.0x | 1452 | 29.2 | 2.92 | -1.02 | +0.134 | 1.16 | 66.41 | 17.16 | 0.53 | 27 | 71.5 | 27.6 | 0.0 | 141 |
| FILTER risk 0.35% 1.5x | 737 | 29.0 | 3.05 | -1.03 | +0.153 | 1.15 | 23.58 | 7.82 | 0.38 | 17 | 56.5 | 15.6 | 0.0 | 353 |
| FILTER risk 0.35% 1.0x | 737 | 29.0 | 3.06 | -1.01 | +0.169 | 1.17 | 26.85 | 7.40 | 0.37 | 17 | 60.2 | 13.2 | 0.0 | 352 |
| FILTER risk 0.5% 1.5x | 737 | 29.0 | 3.05 | -1.03 | +0.153 | 1.14 | 32.09 | 11.32 | 0.54 | 17 | 63.8 | 27.7 | 0.0 | 245 |
| FILTER risk 0.5% 1.0x | 737 | 29.0 | 3.06 | -1.01 | +0.169 | 1.17 | 36.67 | 10.72 | 0.53 | 17 | 66.9 | 24.9 | 0.0 | 244 |

- no filter: real +0.134 R vs random +0.002, +0.021, +0.134 (beats 2 of 3)
- FILTER: real +0.169 R vs random +0.080, -0.022, +0.133 (beats 3 of 3)

## Out-of-sample (2022-2026)

| Setting | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak | MC pass % | MC bot -7% % | MC breach % | Median days |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| no filter risk 0.35% 1.5x | 583 | 34.5 | 2.44 | -1.02 | +0.171 | 1.23 | 23.00 | 5.33 | 1.02 | 10 | 83.4 | 8.6 | 0.0 | 262 |
| no filter risk 0.35% 1.0x | 583 | 34.8 | 2.43 | -1.02 | +0.184 | 1.25 | 24.95 | 4.96 | 1.02 | 10 | 86.0 | 7.0 | 0.0 | 254 |
| no filter risk 0.5% 1.5x | 583 | 34.5 | 2.44 | -1.02 | +0.171 | 1.21 | 32.97 | 8.57 | 1.36 | 10 | 79.8 | 19.2 | 0.0 | 149 |
| no filter risk 0.5% 1.0x | 583 | 34.8 | 2.43 | -1.02 | +0.184 | 1.23 | 36.00 | 7.75 | 1.36 | 10 | 81.7 | 17.5 | 0.0 | 146 |
| FILTER risk 0.35% 1.5x | 289 | 34.6 | 2.62 | -1.02 | +0.240 | 1.33 | 15.54 | 3.02 | 0.36 | 10 | 71.7 | 2.9 | 0.0 | 380 |
| FILTER risk 0.35% 1.0x | 289 | 34.6 | 2.63 | -1.01 | +0.252 | 1.35 | 16.35 | 2.83 | 0.35 | 10 | 74.0 | 2.3 | 0.0 | 376 |
| FILTER risk 0.5% 1.5x | 289 | 34.6 | 2.62 | -1.02 | +0.240 | 1.32 | 23.38 | 4.54 | 0.58 | 10 | 82.2 | 10.0 | 0.0 | 253 |
| FILTER risk 0.5% 1.0x | 289 | 34.6 | 2.63 | -1.01 | +0.252 | 1.34 | 24.64 | 4.43 | 0.57 | 10 | 84.0 | 9.1 | 0.0 | 247 |

- no filter: real +0.184 R vs random +0.022, +0.034, -0.010 (beats 3 of 3)
- FILTER: real +0.252 R vs random +0.074, +0.097, +0.117 (beats 3 of 3)

## Verdict

Risk chosen on in-sample Monte Carlo pass rate: **0.5%**.

Out-of-sample, 1.5x costs: **READY**

