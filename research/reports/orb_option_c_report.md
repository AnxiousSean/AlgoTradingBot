# Option C: lower ORB risk + losing-streak pause

Generated 2026-12-05 06:24 from 5094353 1-minute bars (2010-11-14 23:02:00 to 2026-11-13 21:14:00 UTC); 7 backtests in 821 s. ORB 5m, range stop, 1.5x costs unless stated. Each calendar year is a fresh $5,000 account. Monte Carlo: 10000 runs resampling days of the same period, Step 1 target 8%, bot stops at -2.5% a day and -7% total, firm limits 4% daily / 10% static, streak pause applied as days are walked forward.

Pause rule: after N losing trades in a row, no new trades for the rest of that day and the next D trading days; the count then starts again. Lot size never increases after a loss.

## Step 1 - choose on IN-SAMPLE (2010-2021, 1.5x costs)

| Setting | Trades | Win % | PF | Net % | Max DD % | Worst day % | Lose streak | MC pass % | MC bot -7% stop % | MC breach % | Median days to pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| risk 0.25%, no pause | 1452 | 29.1 | 1.14 | 30.34 | 11.34 | 0.28 | 27 | 63.7 | 11.6 | 0.0 | 342 |
| risk 0.25%, pause after 3 losses +1d | 1340 | 29.0 | 1.11 | 21.40 | 11.75 | 0.28 | 29 | 50.5 | 13.8 | 0.0 | 383 |
| risk 0.25%, pause after 4 losses +1d | 1393 | 29.1 | 1.14 | 28.62 | 11.88 | 0.28 | 25 | 60.2 | 11.4 | 0.0 | 365 |
| risk 0.25%, pause after 5 losses +1d | 1414 | 28.9 | 1.13 | 27.01 | 11.30 | 0.28 | 25 | 59.2 | 12.8 | 0.0 | 358 |
| risk 0.25%, pause after 3 losses +2d | 1237 | 28.8 | 1.12 | 21.97 | 11.29 | 0.28 | 27 | 48.7 | 12.1 | 0.0 | 391 |
| risk 0.25%, pause after 4 losses +2d | 1340 | 28.9 | 1.13 | 26.26 | 8.94 | 0.28 | 20 | 56.2 | 11.8 | 0.0 | 375 |
| risk 0.35%, no pause | 1452 | 29.1 | 1.14 | 43.36 | 14.27 | 0.38 | 27 | 71.3 | 21.7 | 0.0 | 237 |
| risk 0.35%, pause after 3 losses +1d | 1340 | 29.0 | 1.11 | 31.12 | 17.12 | 0.38 | 29 | 62.8 | 25.4 | 0.0 | 269 |
| risk 0.35%, pause after 4 losses +1d | 1393 | 29.1 | 1.14 | 41.07 | 14.83 | 0.38 | 25 | 69.5 | 21.7 | 0.0 | 249 |
| risk 0.35%, pause after 5 losses +1d | 1414 | 28.9 | 1.13 | 38.43 | 14.48 | 0.38 | 25 | 67.8 | 23.7 | 0.0 | 246 |
| risk 0.35%, pause after 3 losses +2d | 1237 | 28.8 | 1.12 | 31.35 | 16.61 | 0.38 | 27 | 61.8 | 23.3 | 0.0 | 290 |
| risk 0.35%, pause after 4 losses +2d | 1340 | 28.9 | 1.13 | 37.42 | 12.89 | 0.38 | 20 | 66.6 | 22.7 | 0.0 | 263 |
| risk 0.5%, no pause | 1452 | 29.1 | 1.13 | 56.24 | 18.03 | 0.54 | 27 | 67.6 | 31.5 | 0.0 | 143 |
| risk 0.5%, pause after 3 losses +1d | 1340 | 29.0 | 1.09 | 36.95 | 24.19 | 0.54 | 29 | 61.0 | 36.5 | 0.0 | 170 |
| risk 0.5%, pause after 4 losses +1d | 1393 | 29.1 | 1.13 | 52.20 | 18.70 | 0.54 | 25 | 67.1 | 31.5 | 0.0 | 155 |
| risk 0.5%, pause after 5 losses +1d | 1414 | 28.9 | 1.12 | 49.51 | 17.99 | 0.54 | 25 | 65.5 | 33.2 | 0.0 | 152 |
| risk 0.5%, pause after 3 losses +2d | 1237 | 28.8 | 1.10 | 36.55 | 23.57 | 0.54 | 27 | 61.4 | 35.3 | 0.0 | 189 |
| risk 0.5%, pause after 4 losses +2d | 1340 | 28.9 | 1.12 | 46.08 | 19.63 | 0.54 | 20 | 64.7 | 33.5 | 0.0 | 162 |

Rule fixed before looking at out-of-sample: pick the highest in-sample Monte Carlo pass rate (ties: fewer -7% stops). **Chosen: risk 0.35%, no pause.**

## Step 2 - check the chosen setting ONCE on OUT-OF-SAMPLE (2022-2026)

| Setting | Trades | Win % | PF | Net % | Max DD % | Worst day % | Lose streak | MC pass % | MC bot -7% stop % | MC breach % | Median days to pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| risk 0.35%, no pause 1.5x | 583 | 34.5 | 1.23 | 23.00 | 5.33 | 1.02 | 10 | 83.4 | 8.6 | 0.0 | 262 |
| risk 0.35%, no pause 1.0x | 583 | 34.8 | 1.25 | 24.95 | 4.96 | 1.02 | 10 | 86.0 | 7.0 | 0.0 | 254 |
| previous default: risk 0.5%, no pause 1.5x | 583 | 34.5 | 1.21 | 32.97 | 8.57 | 1.36 | 10 | 79.8 | 19.2 | 0.0 | 149 |

Verdict for the chosen setting (OOS, 1.5x): **NOT READY: PF 1.23 < 1.25**

## For reference only: every setting on OUT-OF-SAMPLE (1.5x)

Not used for choosing; shown so it is visible whether the choice was lucky or typical.

| Setting | Trades | Win % | PF | Net % | Max DD % | Worst day % | Lose streak | MC pass % | MC bot -7% stop % | MC breach % | Median days to pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| risk 0.25%, no pause | 565 | 34.3 | 1.18 | 12.42 | 4.68 | 0.68 | 10 | 62.6 | 4.0 | 0.0 | 404 |
| risk 0.25%, pause after 3 losses +1d | 528 | 33.9 | 1.14 | 8.86 | 6.70 | 0.68 | 13 | 45.9 | 5.9 | 0.0 | 441 |
| risk 0.25%, pause after 4 losses +1d | 548 | 33.6 | 1.15 | 9.74 | 5.46 | 0.68 | 9 | 50.5 | 5.6 | 0.0 | 428 |
| risk 0.25%, pause after 5 losses +1d | 558 | 34.1 | 1.15 | 10.31 | 4.40 | 0.68 | 10 | 53.4 | 5.3 | 0.0 | 417 |
| risk 0.25%, pause after 3 losses +2d | 493 | 32.9 | 1.11 | 6.38 | 7.73 | 0.68 | 14 | 33.5 | 7.3 | 0.0 | 465 |
| risk 0.25%, pause after 4 losses +2d | 528 | 33.0 | 1.11 | 7.04 | 7.39 | 0.68 | 10 | 38.4 | 7.3 | 0.0 | 445 |
| risk 0.35%, no pause | 583 | 34.5 | 1.23 | 23.00 | 5.33 | 1.02 | 10 | 83.4 | 8.6 | 0.0 | 262 |
| risk 0.35%, pause after 3 losses +1d | 544 | 34.0 | 1.17 | 16.65 | 7.88 | 1.02 | 13 | 71.1 | 12.7 | 0.0 | 297 |
| risk 0.35%, pause after 4 losses +1d | 566 | 33.7 | 1.18 | 17.65 | 7.11 | 1.02 | 9 | 74.6 | 12.0 | 0.0 | 290 |
| risk 0.35%, pause after 5 losses +1d | 576 | 34.2 | 1.20 | 20.36 | 5.50 | 1.02 | 10 | 79.2 | 10.5 | 0.0 | 272 |
| risk 0.35%, pause after 3 losses +2d | 505 | 32.5 | 1.11 | 10.17 | 10.42 | 1.02 | 14 | 55.3 | 18.3 | 0.0 | 338 |
| risk 0.35%, pause after 4 losses +2d | 546 | 33.2 | 1.14 | 13.68 | 10.11 | 1.02 | 10 | 65.0 | 15.7 | 0.0 | 315 |
| risk 0.5%, no pause | 583 | 34.5 | 1.21 | 32.97 | 8.57 | 1.36 | 10 | 79.8 | 19.2 | 0.0 | 149 |
| risk 0.5%, pause after 3 losses +1d | 544 | 34.0 | 1.16 | 23.32 | 12.32 | 1.36 | 13 | 71.8 | 25.9 | 0.0 | 178 |
| risk 0.5%, pause after 4 losses +1d | 566 | 33.7 | 1.17 | 25.66 | 10.37 | 1.36 | 9 | 74.0 | 24.4 | 0.0 | 164 |
| risk 0.5%, pause after 5 losses +1d | 576 | 34.2 | 1.18 | 28.10 | 8.33 | 1.36 | 10 | 75.8 | 22.9 | 0.0 | 156 |
| risk 0.5%, pause after 3 losses +2d | 505 | 32.5 | 1.11 | 14.70 | 15.51 | 1.36 | 14 | 62.6 | 32.8 | 0.0 | 204 |
| risk 0.5%, pause after 4 losses +2d | 546 | 33.2 | 1.13 | 19.34 | 15.37 | 1.36 | 10 | 67.9 | 29.2 | 0.0 | 183 |

## Check: the bot's own pause vs the offline pause (full period, risk 0.35%, pause after 4 losses +1d)

- in the bot: 1968 trades, net +57.27%, PF 1.15
- applied afterwards: 1959 trades, net +58.72%, PF 1.15

