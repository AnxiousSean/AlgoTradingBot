# VWAPMR research report (BTC)

Generated 2026-12-05 14:37 from 4882879 1-minute bars, 2017-08-17 04:01:00 to 2026-12-05 00:00:00 UTC. In-sample before 2024-02-19 NY, out-of-sample after. 6 backtests in 3052 s. Market: BTCUSD (Binance BTCUSDT 1-minute data). 1 lot = 1 BTC, 1:2 leverage, 30% margin cap (at most about $3,000 of BTC on $5,000). Day = 00:00-24:00 UTC, entries 00:15-23:00, all closed 23:55; no new trades Friday afternoon to Monday morning (weekend rules). Costs: 0.04% of price round trip; 1.5x = 0.06%. Each calendar year is a fresh $5,000 account.

Strategy: 1-minute bars. Price stretches beyond VWAP +- 2 standard deviations, then a bar closes back inside as a reversal bar: trade toward VWAP. Stop beyond the stretch by 0.25 x ATR(14) (at least 0.03% of price), target VWAP if at least 1R away, 30-minute limit, 5-minute pause between trades, at most 10 a day, risk 0.25% ($12.50). VWAP = session average typical price (no real volume in CFD data). (Times above are New York; on BTC the day is the UTC day.)

Settings were fixed in advance (from the source / common practice); nothing was tuned on this data.

## Out-of-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VWAPMR NO COSTS | 6627 | 33.9 | 2.10 | -0.96 | 0.078 | 1.07 | 20.13 | 3.99 | 1.07 | 16 |
| VWAPMR 1.0x | 6627 | 31.5 | 1.86 | -1.36 | -0.345 | 0.69 | -85.73 | 86.08 | 0.96 | 20 |
| VWAPMR 1.5x | 6627 | 30.2 | 1.75 | -1.55 | -0.557 | 0.57 | -112.72 | 112.77 | 0.97 | 20 |
| VWAPMR RANDOM seed1 1.0x | 6494 | 30.0 | 1.97 | -1.36 | -0.363 | 0.67 | -89.78 | 90.15 | 1.43 | 22 |
| VWAPMR RANDOM seed2 1.0x | 6474 | 30.5 | 1.98 | -1.36 | -0.340 | 0.70 | -84.77 | 85.02 | 1.24 | 23 |
| VWAPMR RANDOM seed3 1.0x | 6486 | 31.3 | 1.99 | -1.37 | -0.315 | 0.71 | -78.85 | 78.96 | 1.12 | 25 |

## In-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VWAPMR NO COSTS | 15186 | 34.0 | 1.83 | -0.95 | -0.009 | 0.89 | -97.55 | 101.56 | 1.92 | 21 |
| VWAPMR 1.0x | 15186 | 31.9 | 1.65 | -1.24 | -0.322 | 0.65 | -305.86 | 306.47 | 2.07 | 23 |
| VWAPMR 1.5x | 15185 | 30.6 | 1.57 | -1.38 | -0.478 | 0.56 | -368.80 | 369.12 | 2.14 | 28 |
| VWAPMR RANDOM seed1 1.0x | 14817 | 32.1 | 1.71 | -1.25 | -0.302 | 0.73 | -239.54 | 239.54 | 2.00 | 19 |
| VWAPMR RANDOM seed2 1.0x | 14829 | 31.7 | 1.75 | -1.25 | -0.300 | 0.71 | -265.46 | 266.14 | 1.84 | 20 |
| VWAPMR RANDOM seed3 1.0x | 14850 | 31.7 | 1.73 | -1.24 | -0.300 | 0.71 | -261.27 | 262.10 | 2.22 | 22 |

## Monte Carlo (out-of-sample, 1.5x costs, 10000 runs, Step 1 target 8%)

| Config | Pass % | Firm breach % | Bot -7% stop % | Unfinished % | Median days to pass | Verdict |
|---|---:|---:|---:|---:|---:|---|
| VWAPMR 1.5x | 0.0 | 0.0 | 100.0 | 0.0 | - | NOT READY: PF 0.57 < 1.25; max DD 112.77% > 6.0% |

## Real signal vs random direction (1x costs; real = 'VWAPMR 1.0x')

- Out-of-sample: real -0.345 R over 6627 trades; random -0.363, -0.340, -0.315 (mean -0.339); real beats 1 of 3.
- In-sample: real -0.322 R over 15186 trades; random -0.302, -0.300, -0.300 (mean -0.300); real beats 0 of 3.

## Robustness: parameters +-20% (IN-SAMPLE, 1x costs)

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BASE (defaults) | 15186 | 31.9 | 1.65 | -1.24 | -0.322 | 0.65 | -305.86 | 306.47 | 2.07 | 23 |

## Exit reasons and trades per day (full period, 1x costs)

- **VWAPMR NO COSTS**: 21813 trades on 2423 days (9.0 per trading day); STOP 12032, STOP_IN_FILL_BAR 1284, TARGET 2325, TARGET_PASSED 101, TIME_STOP 6071; median hold 11 min; 1284 adjusted for stop-in-fill-bar
- **VWAPMR 1.0x**: 21813 trades on 2423 days (9.0 per trading day); STOP 12032, STOP_IN_FILL_BAR 1284, TARGET 2325, TARGET_PASSED 101, TIME_STOP 6071; median hold 11 min; 1284 adjusted for stop-in-fill-bar

## Acceptance (OOS, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, MC breach < 15%)

- VWAPMR 1.5x: **NOT READY: PF 0.57 < 1.25; max DD 112.77% > 6.0%**
## Position size

Planned risk per trade (1x costs, full period): median $2.76, average $3.64 (target 0.25% of $5,000 = $12.50). Lower than target means the margin cap or the minimum lot limited the position.

