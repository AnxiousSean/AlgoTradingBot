# VWAPMR research report (NAS100)

Generated 2026-12-05 12:52 from 5094353 1-minute bars, 2010-11-14 23:02:00 to 2026-11-13 21:14:00 UTC. In-sample before 2022-01-25 NY, out-of-sample after. 14 backtests in 3872 s. Costs: 2.5 points round trip at NAS100 30,000 (scaled with price); 1.5x = 3.75 points. Each calendar year is a fresh $5,000 account.

Strategy: 1-minute bars. Price stretches beyond VWAP +- 2 standard deviations, then a bar closes back inside as a reversal bar: trade toward VWAP. Stop beyond the stretch by 0.25 x ATR(14) (at least 0.03% of price), target VWAP if at least 1R away, 30-minute limit, 5-minute pause between trades, at most 10 a day, risk 0.25% ($12.50). VWAP = session average typical price (no real volume in CFD data).

Settings were fixed in advance (from the source / common practice); nothing was tuned on this data.

## Out-of-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VWAPMR NO COSTS | 4158 | 31.7 | 2.09 | -0.97 | -0.002 | 1.01 | 2.88 | 23.99 | 1.76 | 22 |
| VWAPMR 1.0x | 4158 | 31.3 | 2.02 | -1.07 | -0.103 | 0.87 | -70.67 | 74.18 | 1.86 | 22 |
| VWAPMR 1.5x | 4158 | 31.0 | 1.99 | -1.12 | -0.154 | 0.81 | -106.64 | 109.07 | 1.88 | 22 |
| VWAPMR RANDOM seed1 1.0x | 3891 | 31.8 | 2.04 | -1.08 | -0.086 | 0.87 | -65.55 | 75.26 | 1.55 | 21 |
| VWAPMR RANDOM seed2 1.0x | 3899 | 32.6 | 2.06 | -1.08 | -0.054 | 0.93 | -38.57 | 41.66 | 1.72 | 21 |
| VWAPMR RANDOM seed3 1.0x | 3887 | 32.2 | 1.99 | -1.08 | -0.089 | 0.90 | -53.27 | 59.57 | 1.75 | 19 |

## In-sample

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| VWAPMR NO COSTS | 10889 | 32.4 | 2.06 | -0.98 | 0.005 | 0.99 | -7.43 | 23.63 | 1.69 | 22 |
| VWAPMR 1.0x | 10889 | 32.0 | 1.96 | -1.10 | -0.121 | 0.84 | -204.14 | 207.30 | 1.94 | 22 |
| VWAPMR 1.5x | 10889 | 31.7 | 1.93 | -1.16 | -0.184 | 0.78 | -301.71 | 304.53 | 2.07 | 22 |
| VWAPMR RANDOM seed1 1.0x | 10097 | 31.7 | 2.00 | -1.10 | -0.114 | 0.86 | -164.88 | 173.25 | 1.55 | 29 |
| VWAPMR RANDOM seed2 1.0x | 10092 | 32.3 | 2.02 | -1.10 | -0.089 | 0.88 | -144.76 | 150.22 | 1.90 | 27 |
| VWAPMR RANDOM seed3 1.0x | 10073 | 32.3 | 2.01 | -1.10 | -0.096 | 0.89 | -134.64 | 142.56 | 1.92 | 24 |

## Monte Carlo (out-of-sample, 1.5x costs, 10000 runs, Step 1 target 8%)

| Config | Pass % | Firm breach % | Bot -7% stop % | Unfinished % | Median days to pass | Verdict |
|---|---:|---:|---:|---:|---:|---|
| VWAPMR 1.5x | 1.5 | 0.0 | 98.5 | 0.0 | 66 | NOT READY: PF 0.81 < 1.25; max DD 109.07% > 6.0% |

## Real signal vs random direction (1x costs; real = 'VWAPMR 1.0x')

- Out-of-sample: real -0.103 R over 4158 trades; random -0.086, -0.054, -0.089 (mean -0.077); real beats 0 of 3.
- In-sample: real -0.121 R over 10889 trades; random -0.114, -0.089, -0.096 (mean -0.100); real beats 0 of 3.

## Robustness: parameters +-20% (IN-SAMPLE, 1x costs)

| Config | Trades | Win % | Avg win R | Avg loss R | Exp. R | PF | Net % | Max DD % | Worst day % | Lose streak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BASE (defaults) | 10889 | 32.0 | 1.96 | -1.10 | -0.121 | 0.84 | -204.14 | 207.30 | 1.94 | 22 |
| VWAPMR_BAND_SD 2.0 -> 1.6 | 16413 | 32.8 | 1.81 | -1.11 | -0.149 | 0.81 | -358.74 | 362.54 | 1.97 | 21 |
| VWAPMR_BAND_SD 2.0 -> 2.4 | 5747 | 31.4 | 2.03 | -1.10 | -0.116 | 0.86 | -97.93 | 97.93 | 1.64 | 23 |
| VWAPMR_STOP_ATR 0.25 -> 0.2 | 11020 | 31.4 | 2.05 | -1.11 | -0.120 | 0.85 | -198.60 | 202.27 | 1.89 | 22 |
| VWAPMR_STOP_ATR 0.25 -> 0.3 | 10790 | 32.8 | 1.89 | -1.10 | -0.116 | 0.85 | -197.56 | 200.25 | 1.92 | 22 |
| VWAPMR_MIN_RR 1.0 -> 0.8 | 11153 | 32.7 | 1.90 | -1.10 | -0.119 | 0.84 | -205.71 | 208.51 | 1.94 | 22 |
| VWAPMR_MIN_RR 1.0 -> 1.2 | 10579 | 31.3 | 2.02 | -1.10 | -0.126 | 0.84 | -205.68 | 208.44 | 1.94 | 21 |
| VWAPMR_MAX_HOLD_MIN 30 -> 24 | 10948 | 33.4 | 1.79 | -1.09 | -0.128 | 0.82 | -224.25 | 227.23 | 1.94 | 20 |
| VWAPMR_MAX_HOLD_MIN 30 -> 36 | 10858 | 30.9 | 2.07 | -1.11 | -0.125 | 0.85 | -204.32 | 207.86 | 1.94 | 22 |

## Exit reasons and trades per day (full period, 1x costs)

- **VWAPMR NO COSTS**: 15047 trades on 3756 days (4.0 per trading day); STOP 8674, STOP_IN_FILL_BAR 1140, TARGET 2382, TARGET_PASSED 104, TIME_STOP 2747; median hold 8 min; 1140 adjusted for stop-in-fill-bar
- **VWAPMR 1.0x**: 15047 trades on 3756 days (4.0 per trading day); STOP 8674, STOP_IN_FILL_BAR 1140, TARGET 2382, TARGET_PASSED 104, TIME_STOP 2747; median hold 8 min; 1140 adjusted for stop-in-fill-bar

## Acceptance (OOS, 1.5x costs: >=100 trades, PF >= 1.25, max DD <= 6%, worst day <= 2.5%, MC breach < 15%)

- VWAPMR 1.5x: **NOT READY: PF 0.81 < 1.25; max DD 109.07% > 6.0%**
## Position size

Planned risk per trade (1x costs, full period): median $8.96, average $8.58 (target 0.25% of $5,000 = $12.50). Lower than target means the margin cap or the minimum lot limited the position.

